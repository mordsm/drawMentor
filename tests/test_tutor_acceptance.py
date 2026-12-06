from __future__ import annotations

import asyncio
import base64
import struct
import zlib
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.coaching.session_manager import CoachingSessionManager
from drawmentor.db.models import Base, Student
from drawmentor.db.session import get_db
from drawmentor.dependencies import get_image_storage, get_model_provider
from drawmentor.main import create_app
from drawmentor.model_provider import MockModelProvider
from drawmentor.schemas.assessment import AssessmentOutput, ImageRegion, SkillAssessment, VisualFinding
from drawmentor.decision_engine import DecisionEngine
from drawmentor.services.image_storage import LocalImageStorageService
from drawmentor.svg_demos import build_skill_demonstration, generate_evidence_overlay_svg


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def make_synthetic_png(width: int, height: int, pixel_fn) -> bytes:
    """Create a genuine valid 8-bit RGB PNG using pure Python stdlib."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type None
        for x in range(width):
            r, g, b = pixel_fn(x, y, width, height)
            raw.extend((r & 0xFF, g & 0xFF, b & 0xFF))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def make_cube_drawing_png(variant: int = 1) -> bytes:
    """High-contrast line drawing of a cube on white paper (variant 1 vs variant 2 differ meaningfully)."""
    def px(x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
        # Paper background
        bg = (245, 243, 238)
        # Front square
        in_border = (
            (abs(x - 36) <= 1 or abs(x - 108) <= 1) and 48 <= y <= 120
            or (abs(y - 48) <= 1 or abs(y - 120) <= 1) and 36 <= x <= 108
        )
        if in_border:
            return (25, 25, 25)
        if variant == 1:
            # Simple receding diagonal lines
            if 108 <= x <= 148 and abs((y - 48) + int((x - 108) * 0.45)) <= 2:
                return (30, 30, 30)
            if 108 <= x <= 148 and abs((y - 120) + int((x - 108) * 0.45)) <= 2:
                return (30, 30, 30)
        else:
            # Significantly altered shading + horizon + extra receding cube
            if abs(y - 26) <= 1 and 10 <= x <= w - 10:
                return (35, 110, 100)
            if 108 <= x <= 152 and 32 <= y <= 112:
                return (110, 105, 98)  # shaded side plane
            if 40 <= x <= 104 and 52 <= y <= 116 and (x + y) % 5 == 0:
                return (80, 80, 80)
        return bg

    return make_synthetic_png(160, 160, px)


def make_blurry_blank_png() -> bytes:
    return make_synthetic_png(160, 160, lambda x, y, w, h: (210, 210, 210))


def make_dark_png() -> bytes:
    return make_synthetic_png(160, 160, lambda x, y, w, h: (12, 12, 12))


def make_occluded_hand_png() -> bytes:
    def px(x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
        # Bright paper edges, solid dark hand covering middle 60%
        if 32 <= x <= 128 and 32 <= y <= 128:
            return (18, 15, 14)
        return (245, 245, 240)
    return make_synthetic_png(160, 160, px)


def make_client(tmp_path: Path, db_name: str = "test.db", provider=None) -> TestClient:
    db_file = tmp_path / db_name
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    storage = LocalImageStorageService(tmp_path / "images", "/images")
    active_provider = provider or MockModelProvider()

    app = create_app(initialize_database=False)

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_image_storage] = lambda: storage
    app.dependency_overrides[get_model_provider] = lambda: active_provider
    return TestClient(app)


# --- 1. MODEL TRANSPARENCY & NO SILENT MOCK FALLBACK ---
def test_model_status_transparency_and_no_silent_fallback(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    health = client.get("/health").json()
    status = client.get("/model-status").json()
    assert health["model_provider"] == "mock"
    assert health["is_mock"] is True
    assert status["silent_mock_fallback_disabled"] is True
    assert "Mock" in status["banner_he"]

    class BrokenOpenAIProvider:
        is_mock = False
        model = "gpt-4.1-mini"

        async def analyze_image(self, **kwargs):
            raise RuntimeError("Simulated 503 OpenAI outage")

        async def generate_structured_text(self, **kwargs):
            raise RuntimeError("Simulated 503 OpenAI outage")

    fail_client = make_client(tmp_path, db_name="fail.db", provider=BrokenOpenAIProvider())
    fail_client.post("/students", json={"student_id": "s-outage", "experience_level": "beginner"})
    up = fail_client.post(
        "/drawings",
        data={"student_id": "s-outage", "task_description": "Draw cube", "student_intent": "3D cube"},
        files={"file": ("cube.png", make_cube_drawing_png(1), "image/png")},
    )
    drawing_id = up.json()["drawing_id"]
    fb = fail_client.post(
        "/feedback",
        json={
            "request_id": "req-outage-1",
            "student_id": "s-outage",
            "drawing_id": drawing_id,
            "requested_categories": ["perspective.one_point"],
        },
    ).json()
    assert fb["status"] == "provider_failed"
    assert fb["is_mock"] is False
    assert fb["model_provider"] == "openai"
    assert fb["assessment"] is None
    assert fb["teaching"] is None
    assert "503" in fb["provider_error"]


# --- 2. MULTI-LEVEL ADAPTATION (BEGINNER vs INTERMEDIATE vs ADVANCED) ---
def test_multi_level_student_plans_and_adaptation(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    for sid, level, goals in [
        ("s-beg", "beginner", ["לשלוט בקו ובפרופורציות"]),
        ("s-mid", "intermediate", ["פרספקטיבה בשתי נקודות מגוז"]),
        ("s-adv", "advanced", ["פרספקטיבה בשלוש נקודות מגוז", "מרקמים"]),
    ]:
        client.post("/students", json={"student_id": sid, "experience_level": level, "learning_goals": goals})

    beg_plan = client.get("/students/s-beg/plan").json()
    mid_plan = client.get("/students/s-mid/plan").json()
    adv_plan = client.get("/students/s-adv/plan").json()

    assert beg_plan["current_focus"]["skill_id"] == "line_control"
    assert mid_plan["current_focus"]["level"] >= 2
    assert adv_plan["current_focus"]["skill_id"] in ("perspective.three_point", "textures", "perspective.two_point")
    assert beg_plan["current_focus"]["skill_id"] != adv_plan["current_focus"]["skill_id"]

    # Verify student can change pace, focus skill, and consciously skip
    updated = client.post(
        "/students/s-beg/plan/preferences",
        json={"pace": "intensive", "selected_focus_skill": "proportion"},
    ).json()
    assert updated["pace"]["pace"] == "intensive"
    assert updated["current_focus"]["skill_id"] == "proportion"

    skipped = client.post(
        "/students/s-beg/plan/skip",
        json={"skill_id": "line_control", "reason": "כבר שולט בקווים"},
    ).json()
    assert "line_control" in skipped["skipped_skills"]
    decisions = client.get("/students/s-beg/decisions").json()["decisions"]
    assert any(d["rule_id"] == "RULE_STUDENT_CONSCIOUS_SKIP" for d in decisions)


# --- 3. RULE-BASED DECISION ENGINE ---
def test_rule_based_decision_engine_all_rules() -> None:
    engine = DecisionEngine()

    def make_asmt(cat: str, score: float, conf: float = 0.8, rec: str = "one_off") -> AssessmentOutput:
        return AssessmentOutput(
            improvement_findings=[
                VisualFinding(
                    finding_id="f1",
                    category=cat,
                    observation="test obs",
                    interpretation="test interp",
                    severity="medium",
                    confidence=conf,
                    recurrence_type=rec,  # type: ignore[arg-type]
                )
            ],
            skill_assessments=[SkillAssessment(skill_id=cat, score=score, confidence=conf, evidence_finding_ids=["f1"])],
            primary_improvement_id="f1",
        )

    d_prop = engine.decide(assessment=make_asmt("proportion", 0.50), skill_history={})
    assert d_prop.rule_id == "RULE_PROPORTION_RATIO_DRILL"
    assert d_prop.recommended_exercise_id == "proportion_ratio_grid"

    d_persp2 = engine.decide(assessment=make_asmt("perspective.two_point", 0.50), skill_history={})
    assert d_persp2.rule_id == "RULE_PERSPECTIVE_2PT_VANISHING_POINT"
    assert d_persp2.recommended_exercise_id == "perspective_vp_2pt"

    d_light = engine.decide(assessment=make_asmt("light_and_shadow", 0.48), skill_history={})
    assert d_light.rule_id == "RULE_SHADING_SINGLE_LIGHT"
    assert d_light.recommended_exercise_id == "single_light_source_planes"

    d_rec = engine.decide(
        assessment=make_asmt("proportion", 0.42, rec="recurring"),
        skill_history={"proportion": [0.40, 0.45]},
    )
    assert d_rec.rule_id == "RULE_RECURRING_DIFFICULTY_BREAKDOWN"
    assert d_rec.action == "alternative_explanation"
    assert len(d_rec.breakdown_steps) >= 3

    d_unc = engine.decide(
        assessment=AssessmentOutput(requires_clarification=True, clarification_question="clarify?"),
        skill_history={},
    )
    assert d_unc.rule_id == "RULE_UNCERTAINTY_DIAGNOSTIC"

    d_adv = engine.decide(
        assessment=make_asmt("line_control", 0.82),
        skill_history={"line_control": [0.76]},
        attempt_number=2,
    )
    assert d_adv.rule_id == "RULE_MASTERY_ADVANCE"
    assert d_adv.action == "advance"


# --- 4. POOR / BLURRY / DARK / OCCLUDED IMAGE REFUSAL ---
def test_poor_blurry_dark_occluded_images_never_scored(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post("/students", json={"student_id": "s-qual", "experience_level": "beginner"})

    for idx, (label, png_bytes, expected_status) in enumerate(
        [
            ("blurry", make_blurry_blank_png(), "blurry"),
            ("dark", make_dark_png(), "poor_lighting"),
            ("occluded", make_occluded_hand_png(), "occluded"),
        ]
    ):
        up = client.post(
            "/drawings",
            data={"student_id": "s-qual", "task_description": "Draw cube", "student_intent": "3D cube"},
            files={"file": (f"{label}.png", png_bytes, "image/png")},
        )
        drawing_id = up.json()["drawing_id"]
        fb = client.post(
            "/feedback",
            json={
                "request_id": f"req-qual-{idx}",
                "student_id": "s-qual",
                "drawing_id": drawing_id,
                "requested_categories": ["perspective.one_point"],
            },
        ).json()
        assert fb["status"] == "clarification_required", f"Failed for {label}: {fb}"
        assert fb["assessment"]["image_quality_status"] == expected_status
        assert fb["assessment"]["skill_assessments"] == []
        assert fb["teaching"] is None


# --- 5. GEOMETRIC SVG ACCURACY & EVIDENCE-ONLY OVERLAY ---
def test_svg_demos_geometry_and_evidence_only_overlay() -> None:
    d1 = build_skill_demonstration("perspective.one_point")
    assert 'data-vp="VP1"' in d1["svg"]
    assert d1["geometry"]["vanishing_points"][0]["y"] == d1["geometry"]["horizon_y"]

    d2 = build_skill_demonstration("perspective.two_point")
    assert len(d2["geometry"]["vanishing_points"]) == 2
    assert 'data-vp="VP2"' in d2["svg"]

    d3 = build_skill_demonstration("perspective.three_point")
    assert len(d3["geometry"]["vanishing_points"]) == 3
    assert 'data-vp="VP3"' in d3["svg"]

    dl_left = build_skill_demonstration("light_and_shadow", light_source_position="upper left front")
    assert dl_left["geometry"]["cast_shadow_direction"] == "right"
    dl_right = build_skill_demonstration("light_and_shadow", light_source_position="upper right front")
    assert dl_right["geometry"]["cast_shadow_direction"] == "left"

    # Overlay marks ONLY verified regions (no fabricated boxes!)
    no_region = VisualFinding(
        finding_id="f-no-reg", category="proportion", observation="o", interpretation="i",
        severity="medium", confidence=0.8, region=None,
    )
    ov_empty = generate_evidence_overlay_svg([no_region])
    assert ov_empty["verified_regions_count"] == 0
    assert "f-no-reg" not in ov_empty["overlay_svg"]

    with_region = VisualFinding(
        finding_id="f-reg", category="proportion", observation="o", interpretation="i",
        severity="high", confidence=0.85, region=ImageRegion(x=0.2, y=0.3, width=0.4, height=0.4),
    )
    ov_ok = generate_evidence_overlay_svg([no_region, with_region])
    assert ov_ok["verified_regions_count"] == 1
    assert 'data-finding-id="f-reg"' in ov_ok["overlay_svg"]


# --- 6. PERSISTENCE ACROSS RESTART + SAME-DIFFICULTY COMPARISON + KB & WIKI ---
def test_full_loop_persistence_across_restart_and_knowledge_base(tmp_path: Path) -> None:
    client1 = make_client(tmp_path, db_name="persist.db")
    client1.post("/students", json={"student_id": "s-loop", "experience_level": "beginner"})

    # Submit attempt 1 & attempt 2 on same skill
    for attempt in (1, 2):
        up = client1.post(
            "/drawings",
            data={
                "student_id": "s-loop",
                "task_description": "Draw 1-point cube",
                "student_intent": "Vanishing point convergence",
            },
            files={"file": (f"cube_{attempt}.png", make_cube_drawing_png(attempt), "image/png")},
        )
        did = up.json()["drawing_id"]
        fb = client1.post(
            "/feedback",
            json={
                "request_id": f"req-loop-{attempt}",
                "student_id": "s-loop",
                "drawing_id": did,
                "requested_categories": ["perspective.one_point"],
                "practice_duration_seconds": 300,
            },
        ).json()
        assert fb["status"] == "success"
        assert fb["decision"]["rationale_he"]
        assert fb["teaching"]["socratic_questions"]
        assert fb["teaching"]["hints_before_solution"]
        assert fb["teaching"]["understanding_check_question"]
        assert fb["svg_demonstration"]["svg"]

    # Simulate fresh restart against same DB file
    client2 = make_client(tmp_path, db_name="persist.db")
    analytics = client2.get("/students/s-loop/analytics").json()
    assert len(analytics["decisions"]) >= 2
    assert analytics["practice_summary"]["total_practice_seconds"] == 600
    assert len(analytics["same_difficulty_comparisons"]) >= 1

    kb = client2.get("/knowledge-base", params={"skill_id": "perspective.two_point"}).json()
    assert len(kb["exercises"]) >= 1
    wiki = client2.get("/knowledge-base/wiki").json()
    assert "decoupled_mode" in wiki


# --- 7. MANDATORY REAL-TIME COACHING LEVEL 1 ACCEPTANCE TEST ---
def test_realtime_level1_step_by_step_guided_practice(tmp_path: Path) -> None:
    client = make_client(tmp_path, db_name="rt_l1.db")
    client.post("/students", json={"student_id": "s-rt1", "experience_level": "beginner"})

    sess = client.post(
        "/coaching/sessions",
        json={"student_id": "s-rt1", "level": 1, "skill_id": "perspective.one_point"},
    ).json()
    sid = sess["session_id"]
    assert sess["level"] == 1
    assert sess["current_step_index"] == 0
    assert len(sess["steps"]) >= 3

    # Poor blurry capture is rejected without grading
    bad = client.post(
        f"/coaching/sessions/{sid}/step-capture",
        files={"file": ("blur.png", make_blurry_blank_png(), "image/png")},
    ).json()
    assert bad["status"] == "clarification_required"

    # Attempt 1 on step 0 -> gets focused feedback + revision recorded
    cap1 = client.post(
        f"/coaching/sessions/{sid}/step-capture",
        files={"file": ("step1_r1.png", make_cube_drawing_png(1), "image/png")},
    ).json()
    assert cap1["status"] == "success"
    assert cap1["revision_number"] == 1
    assert cap1["svg_demonstration"]["svg"]

    # Ask contextual question during step
    ans = client.post(
        f"/coaching/sessions/{sid}/question",
        json={"question_text": "תראה לי הדגמה של נקודת מגוז", "input_mode": "text"},
    ).json()
    assert ans["status"] == "success"
    assert ans["svg_demonstration"]["svg"]

    # Attempt 2 retake on step 0 -> passes & advances to step 1!
    cap2 = client.post(
        f"/coaching/sessions/{sid}/step-capture",
        files={"file": ("step1_r2.png", make_cube_drawing_png(2), "image/png")},
    ).json()
    assert cap2["status"] == "success"
    assert cap2["step_passed"] is True
    assert cap2["advanced_to_next_step"] is True
    assert cap2["next_step_index"] == 1

    # Conscious skip step 1 -> advances to step 2 with reason persisted
    skipped = client.post(
        f"/coaching/sessions/{sid}/skip-step",
        json={"reason": "תרגלתי כבר קופסאות"},
    ).json()
    assert skipped["current_step_index"] == 2
    assert skipped["steps"][1]["skip_reason"] == "תרגלתי כבר קופסאות"


# --- 8. MANDATORY REAL-TIME COACHING LEVEL 2 ACCEPTANCE TEST ---
def test_realtime_level2_periodic_snapshot_monitoring(tmp_path: Path) -> None:
    client = make_client(tmp_path, db_name="rt_l2.db")
    client.post("/students", json={"student_id": "s-rt2", "experience_level": "beginner"})

    # Create Level 2 session WITHOUT consent first -> must block analysis!
    s_no_consent = client.post(
        "/coaching/sessions",
        json={
            "student_id": "s-rt2",
            "level": 2,
            "skill_id": "light_and_shadow",
            "media_consent_granted": False,
            "interval_seconds": 5,
        },
    ).json()
    sid = s_no_consent["session_id"]
    assert s_no_consent["state"]["monitoring_mode"] == "periodic_snapshots_not_continuous_video"

    blocked = client.post(
        f"/coaching/sessions/{sid}/frame",
        files={"file": ("f1.png", make_cube_drawing_png(1), "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert blocked["status"] == "suppressed"
    assert blocked["suppression_reason"] == "consent_required"
    assert blocked["analyzed"] is False

    # Grant explicit consent
    client.post(f"/coaching/sessions/{sid}/controls", json={"media_consent_granted": True, "camera_active": True})

    # Frame 1 (readable) -> analyzed!
    f1_bytes = make_cube_drawing_png(1)
    r1 = client.post(
        f"/coaching/sessions/{sid}/frame",
        files={"file": ("f1.png", f1_bytes, "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert r1["status"] == "success"
    assert r1["analyzed"] is True
    assert r1["intervened"] is True

    # Identical duplicate frame -> suppressed without calling AI!
    r_dup = client.post(
        f"/coaching/sessions/{sid}/frame",
        files={"file": ("f1_dup.png", f1_bytes, "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert r_dup["status"] == "suppressed"
    assert r_dup["suppression_reason"] == "duplicate_frame"
    assert r_dup["analyzed"] is False

    # Occluded (hand over paper) frame -> suppressed without bad grading!
    r_occ = client.post(
        f"/coaching/sessions/{sid}/frame",
        files={"file": ("hand.png", make_occluded_hand_png(), "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert r_occ["status"] == "suppressed"
    assert r_occ["suppression_reason"] == "poor_frame_occluded"

    # Pause session -> frames ignored until resumed
    client.post(f"/coaching/sessions/{sid}/controls", json={"status": "paused"})
    r_paused = client.post(
        f"/coaching/sessions/{sid}/frame",
        files={"file": ("f2.png", make_cube_drawing_png(2), "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert r_paused["status"] == "suppressed"
    assert r_paused["suppression_reason"] == "session_paused"

    # Resume session -> distinct frame analyzed!
    client.post(f"/coaching/sessions/{sid}/controls", json={"status": "active", "camera_active": True})
    r_resumed = client.post(
        f"/coaching/sessions/{sid}/frame",
        files={"file": ("f2.png", make_cube_drawing_png(2), "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert r_resumed["status"] == "success"
    assert r_resumed["analyzed"] is True
    assert r_resumed["change_score"] > 0.05


# --- 9. MANDATORY REAL-TIME COACHING LEVEL 3 ACCEPTANCE TEST ---
def test_realtime_level3_camera_voice_bargein_silence_and_fallback(tmp_path: Path) -> None:
    client = make_client(tmp_path, db_name="rt_l3.db")
    client.post("/students", json={"student_id": "s-rt3", "experience_level": "intermediate"})

    sess = client.post(
        "/coaching/sessions",
        json={
            "student_id": "s-rt3",
            "level": 3,
            "skill_id": "perspective.two_point",
            "media_consent_granted": True,
            "feedback_frequency": "medium",
        },
    ).json()
    sid = sess["session_id"]

    # WebSocket live session test: voice question + barge-in + repeat + mute + non-intervention + fix verification
    with client.websocket_connect(f"/ws/coaching/{sid}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "session_connected"

        # Voice question in drawing context
        ws.send_json({"type": "voice_question", "text": "למה הקווים האנכיים נוטים לי? תראה הדגמה", "input_mode": "voice"})
        ans = ws.receive_json()
        assert ans["type"] == "tutor_answer"
        assert ans["svg_demonstration"]["svg"]
        assert ans["speech_text_he"]
        assert ans["allow_barge_in"] is True

        # Barge-in interrupts speech and logs event
        ws.send_json({"type": "barge_in"})
        bi = ws.receive_json()
        assert bi["type"] == "barge_in_ack"
        assert bi["session"]["state"]["barge_in_count"] == 1

        # Non-intervention during focused drawing (medium severity issue should NOT interrupt focused work!)
        b64_f1 = base64.b64encode(make_cube_drawing_png(1)).decode("ascii")
        ws.send_json(
            {
                "type": "camera_frame",
                "image_base64": b64_f1,
                "student_activity_state": "focused_drawing",
                "bypass_cooldown": True,
            }
        )
        r_focus = ws.receive_json()
        assert r_focus["type"] == "frame_result"
        assert r_focus["analyzed"] is True
        assert r_focus["intervened"] is False
        assert r_focus["intervention"]["reason"] == "student_focused_no_critical_issue"

        # Proactive correction when student pauses to check (distinct frame 2)
        b64_f2 = base64.b64encode(make_cube_drawing_png(2)).decode("ascii")
        ws.send_json(
            {
                "type": "camera_frame",
                "image_base64": b64_f2,
                "student_activity_state": "paused_for_check",
                "bypass_cooldown": True,
            }
        )
        r_check = ws.receive_json()
        assert r_check["type"] == "frame_result"
        assert r_check["intervened"] is True
        assert r_check["intervention"]["intervention_type"] == "proactive_correction"
        assert r_check["svg_demonstration"]["svg"]

        # Repeat request + Mute control
        ws.send_json({"type": "repeat"})
        rep = ws.receive_json()
        assert rep["type"] == "repeat_utterance"
        assert rep["speech_text_he"]

        ws.send_json({"type": "controls", "is_muted": True})
        muted = ws.receive_json()
        assert muted["session"]["is_muted"] is True

        ws.send_json({"type": "repeat"})
        rep_muted = ws.receive_json()
        assert rep_muted["speech_text_he"] is None

    # Provider/connection failure in Level 3 offers explicit fallback to Level 1 or Level 2
    class FailingLiveProvider:
        is_mock = False
        model = "gpt-4.1-mini"

        async def analyze_image(self, **kwargs):
            raise RuntimeError("Live connection dropped")

        async def generate_structured_text(self, **kwargs):
            raise RuntimeError("Live connection dropped")

    fail_client = make_client(tmp_path, db_name="rt_l3_fail.db", provider=FailingLiveProvider())
    fail_client.post("/students", json={"student_id": "s-l3-fail", "experience_level": "beginner"})
    s_fail = fail_client.post(
        "/coaching/sessions",
        json={"student_id": "s-l3-fail", "level": 3, "skill_id": "proportion", "media_consent_granted": True},
    ).json()
    res_fail = fail_client.post(
        f"/coaching/sessions/{s_fail['session_id']}/frame",
        files={"file": ("live.png", make_cube_drawing_png(1), "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert res_fail["status"] == "provider_failed"
    assert res_fail["recommended_fallback_level"] in (1, 2)
    assert len(res_fail["fallback_options"]) == 2


# --- 10. LEVEL 2 PRIOR-FINDINGS CONTEXT + LEVEL 3 REAL LLM VOICE Q&A + FIX VERIFICATION LOOP ---
def test_level2_prior_findings_and_level3_llm_qa_and_fix_verified(tmp_path: Path) -> None:
    from drawmentor.coaching.session_manager import LiveTutorAnswerOutput

    class SpyInteractiveProvider:
        is_mock = False
        model = "gpt-4.1-mini"

        def __init__(self) -> None:
            self.vision_prompts: list[str] = []
            self.voice_prompts: list[str] = []
            self.call_idx = 0

        async def analyze_image(self, *, system_prompt: str, user_prompt: str, image_url: str, output_schema):
            self.vision_prompts.append(user_prompt)
            self.call_idx += 1
            if self.call_idx == 1:
                return AssessmentOutput(
                    detected_subject="2pt box sketch",
                    improvement_findings=[
                        VisualFinding(
                            finding_id="f-vp2-1",
                            category="perspective.two_point",
                            observation="הקווים האנכיים נוטים שמאלה במקום להיות ניצבים לאופק.",
                            interpretation="יש ליישר את האנכים.",
                            severity="medium",
                            confidence=0.86,
                        )
                    ],
                    skill_assessments=[
                        SkillAssessment(
                            skill_id="perspective.two_point",
                            score=0.48,
                            confidence=0.86,
                            evidence_finding_ids=["f-vp2-1"],
                        )
                    ],
                    primary_improvement_id="f-vp2-1",
                )
            return AssessmentOutput(
                detected_subject="improved 2pt box",
                strengths=[
                    VisualFinding(
                        finding_id="f-vp2-fixed",
                        category="perspective.two_point",
                        observation="האנכים ישרים והפאות מתכנסות בעקביות ל-VP1 ו-VP2.",
                        interpretation="התיקון הצליח.",
                        severity="info",
                        confidence=0.90,
                    )
                ],
                improvement_findings=[],
                skill_assessments=[
                    SkillAssessment(
                        skill_id="perspective.two_point",
                        score=0.86,
                        confidence=0.90,
                        evidence_finding_ids=["f-vp2-fixed"],
                    )
                ],
                primary_strength_id="f-vp2-fixed",
            )

        async def generate_structured_text(self, *, system_prompt: str, user_prompt: str, output_schema):
            self.voice_prompts.append(user_prompt)
            if output_schema is LiveTutorAnswerOutput:
                return LiveTutorAnswerOutput(
                    answer_he="יישר קודם את הקו האנכי הקדמי ב-90 מעלות לקו האופק לפני שתסגור את הפאות.",
                    show_demo=True,
                    demo_skill_id="perspective.two_point",
                    next_check_he="עצור מול המצלמה כשתסיים ואאמת את התיקון.",
                )
            return output_schema.model_validate({})

    spy = SpyInteractiveProvider()
    client = make_client(tmp_path, db_name="rt_fix_loop.db", provider=spy)
    client.post("/students", json={"student_id": "s-fix", "experience_level": "intermediate"})

    sess = client.post(
        "/coaching/sessions",
        json={
            "student_id": "s-fix",
            "level": 3,
            "skill_id": "perspective.two_point",
            "media_consent_granted": True,
        },
    ).json()
    sid = sess["session_id"]

    # Frame 1 -> proactive correction sets pending_fix_category & saves latest_findings_summary
    r1 = client.post(
        f"/coaching/sessions/{sid}/frame",
        files={"file": ("f1.png", make_cube_drawing_png(1), "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert r1["status"] == "success"
    assert r1["intervened"] is True
    assert r1["intervention"]["intervention_type"] == "proactive_correction"

    # Real LLM voice Q&A receives latest visual finding in prompt!
    qa = client.post(
        f"/coaching/sessions/{sid}/question",
        json={"question_text": "איך אני מתקן את הנטייה?", "input_mode": "voice"},
    ).json()
    assert qa["status"] == "success"
    assert qa["is_mock"] is False
    assert "90 מעלות" in qa["answer_he"]
    assert qa["svg_demonstration"]["stages"]
    assert len(spy.voice_prompts) == 1
    assert "הקווים האנכיים נוטים שמאלה" in spy.voice_prompts[0]

    # Frame 2 (improved) -> prompt receives previous snapshot findings AND controller verifies the fix!
    r2 = client.post(
        f"/coaching/sessions/{sid}/frame",
        files={"file": ("f2.png", make_cube_drawing_png(2), "image/png")},
        data={"bypass_cooldown": "true"},
    ).json()
    assert r2["status"] == "success"
    assert r2["intervened"] is True
    assert r2["intervention"]["intervention_type"] == "fix_verified"
    assert r2["intervention"]["fix_verified"] is True
    assert len(spy.vision_prompts) == 2
    assert "Previous snapshot findings to compare against" in spy.vision_prompts[1]
    assert "הקווים האנכיים נוטים שמאלה" in spy.vision_prompts[1]

    # Completing session automatically logs practice time
    client.post(f"/coaching/sessions/{sid}/controls", json={"status": "completed"})
    analytics = client.get("/students/s-fix/analytics").json()
    assert analytics["practice_summary"]["total_practice_seconds"] >= 15


# --- 11. MULTI-STAGE SVGs, EXTENSIBLE KB, RECURRING MISTAKES, TRENDS & DIAGNOSTIC PLAN ---
def test_multistage_svgs_extensible_kb_mistakes_trends_and_diagnostic(tmp_path: Path) -> None:
    for skill in ("perspective.one_point", "perspective.two_point", "perspective.three_point", "light_and_shadow", "proportion", "line_control"):
        demo = build_skill_demonstration(skill)
        assert len(demo["stages"]) == 3
        assert [s["stage_number"] for s in demo["stages"]] == [1, 2, 3]
        assert all("<svg" in s["svg"] for s in demo["stages"])

    client = make_client(tmp_path, db_name="kb_diag.db")
    client.post("/students", json={"student_id": "s-diag", "experience_level": "beginner"})

    # Guided initial diagnostic plan
    diag = client.get("/students/s-diag/diagnostic-plan").json()
    assert diag["diagnosis_mode"] == "initial_diagnostic"
    assert len(diag["requested_categories"]) >= 5

    # Submit 2 drawings with repeated proportion issue -> recurring_mistakes + skill_trends populated
    for i in (1, 2):
        up = client.post(
            "/drawings",
            data={"student_id": "s-diag", "task_description": "Draw cup", "student_intent": "Proportion"},
            files={"file": (f"cup_{i}.png", make_cube_drawing_png(i), "image/png")},
        )
        did = up.json()["drawing_id"]
        client.post(
            "/feedback",
            json={
                "request_id": f"req-diag-{i}",
                "student_id": "s-diag",
                "drawing_id": did,
                "requested_categories": ["proportion"],
                "practice_duration_seconds": 120,
            },
        )
    analytics = client.get("/students/s-diag/analytics").json()
    assert len(analytics["recurring_mistakes"]) >= 1
    assert analytics["recurring_mistakes"][0]["skill_id"] == "proportion"
    assert len(analytics["skill_trends"]["proportion"]) == 2

    # Extensible Knowledge Base create -> search -> delete
    created = client.post(
        "/knowledge-base/entries",
        json={
            "section": "techniques",
            "entry": {
                "skill_id": "perspective.two_point",
                "title_he": "בדיקת עיפרון אופקי למקביליות",
                "summary_he": "החזק עיפרון אופקית כדי לבדוק שיפועים.",
            },
        },
    )
    assert created.status_code == 200
    entry_id = created.json()["entry"]["id"]

    found = client.get("/knowledge-base", params={"q": "בדיקת עיפרון אופקי"}).json()
    assert any(t.get("id") == entry_id for t in found["techniques"])

    deleted = client.delete(f"/knowledge-base/entries/techniques/{entry_id}")
    assert deleted.status_code == 200

