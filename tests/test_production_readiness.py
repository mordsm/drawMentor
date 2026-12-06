from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from drawmentor.config import Settings, get_settings
from drawmentor.db.models import Base
from drawmentor.db.session import get_db
from drawmentor.dependencies import get_image_storage, get_model_provider
from drawmentor.image_quality import HAS_PILLOW, analyze_image_quality, compute_frame_change_score
from drawmentor.main import create_app
from drawmentor.model_provider import MockModelProvider, OpenAIModelProvider
from drawmentor.rate_limit import rate_limiter
from drawmentor.schemas.assessment import AssessmentOutput, SkillAssessment, VisualFinding
from drawmentor.schemas.teaching import Exercise, FeedbackPoint, TeachingOutput
from drawmentor.services.image_storage import LocalImageStorageService
from drawmentor.state_store import InMemoryFrameStore


def _make_jpeg_bytes(kind: str = "cube") -> bytes:
    img = Image.new("RGB", (200, 200), (245, 243, 238))
    draw = ImageDraw.Draw(img)
    if kind == "cube":
        draw.rectangle([40, 60, 120, 140], outline=(20, 20, 20), width=3)
        draw.line([(40, 60), (75, 32), (155, 32), (120, 60)], fill=(25, 25, 25), width=3)
        draw.line([(155, 32), (155, 112), (120, 140)], fill=(25, 25, 25), width=3)
    elif kind == "cube_v2":
        draw.line([(10, 30), (190, 30)], fill=(30, 110, 100), width=3)
        draw.rectangle([45, 70, 130, 155], fill=(200, 195, 185), outline=(15, 15, 15), width=4)
        draw.polygon([(130, 70), (175, 45), (175, 130), (130, 155)], fill=(90, 85, 80), outline=(15, 15, 15))
    elif kind == "blurry":
        img = Image.new("RGB", (200, 200), (210, 210, 210))
    elif kind == "dark":
        img = Image.new("RGB", (200, 200), (10, 10, 10))
    elif kind == "occluded":
        draw.rectangle([38, 38, 162, 162], fill=(16, 14, 14))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _make_prod_client(tmp_path: Path, db_name: str = "prod.db", provider=None) -> TestClient:
    engine = create_engine(f"sqlite:///{tmp_path / db_name}", connect_args={"check_same_thread": False})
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


# --- P0.1: AUTH, TENANT ISOLATION, PROTECTED IMAGES & WEBSOCKET AUTH ---
def test_p0_auth_tenant_isolation_protected_images_and_ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rate_limiter.reset()
    monkeypatch.setenv("PRODUCTION_MODE", "true")
    monkeypatch.setenv("AUTH_MODE", "token")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-strong-prod-secret-key-9876543210")
    monkeypatch.setenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "200")
    get_settings.cache_clear()

    try:
        client = _make_prod_client(tmp_path)

        # Register two separate students
        r_a = client.post(
            "/auth/register",
            json={"email": "alice@example.com", "password": "StrongPassword123!", "student_id": "stu-alice"},
        )
        assert r_a.status_code == 200
        tok_a = r_a.json()["access_token"]

        r_b = client.post(
            "/auth/register",
            json={"email": "bob@example.com", "password": "StrongPassword456!", "student_id": "stu-bob"},
        )
        assert r_b.status_code == 200
        tok_b = r_b.json()["access_token"]

        # Login verification
        login_ok = client.post("/auth/login", json={"email": "alice@example.com", "password": "StrongPassword123!"})
        assert login_ok.status_code == 200
        login_bad = client.post("/auth/login", json={"email": "alice@example.com", "password": "WrongPassword!"})
        assert login_bad.status_code == 401

        # Unauthenticated request rejected with 401
        assert client.get("/students/stu-alice").status_code == 401

        # Cross-tenant access blocked with 403
        assert client.get("/students/stu-alice", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200
        assert client.get("/students/stu-bob", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 403
        assert client.get("/students/stu-bob/plan", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 403

        # Upload drawing as Alice -> Alice can fetch via protected endpoint, Bob gets 403, public /images mount disabled
        up = client.post(
            "/drawings",
            headers={"Authorization": f"Bearer {tok_a}"},
            data={"student_id": "stu-alice", "task_description": "Cube", "student_intent": "3D"},
            files={"file": ("cube.jpg", _make_jpeg_bytes("cube"), "image/jpeg")},
        )
        assert up.status_code == 200
        drawing_id = up.json()["drawing_id"]

        img_a = client.get(f"/drawings/{drawing_id}/image", headers={"Authorization": f"Bearer {tok_a}"})
        assert img_a.status_code == 200
        assert img_a.headers["content-type"] == "image/jpeg"

        img_b = client.get(f"/drawings/{drawing_id}/image", headers={"Authorization": f"Bearer {tok_b}"})
        assert img_b.status_code == 403

        # Coaching session + WebSocket auth enforcement
        sess = client.post(
            "/coaching/sessions",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={"student_id": "stu-alice", "level": 3, "skill_id": "proportion", "media_consent_granted": True},
        )
        assert sess.status_code == 200
        sid = sess.json()["session_id"]

        # Owner token connects cleanly
        with client.websocket_connect(f"/ws/coaching/{sid}?token={tok_a}") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "session_connected"

        # Metrics endpoint includes production flags + X-Request-Id observability header
        m = client.get("/metrics", headers={"Authorization": f"Bearer {tok_a}"})
        assert m.status_code == 200
        assert "X-Request-Id" in m.headers
        assert "X-Process-Time-Ms" in m.headers
        m_body = m.json()
        assert m_body["production_mode"] is True
        assert m_body["auth_mode"] == "token"
        assert m_body["tls_verify_enabled"] is True
        assert m_body["public_images_mount_enabled"] is False
        assert m_body["production_config_issues"] == []
    finally:
        get_settings.cache_clear()


# --- P0.2: TLS VERIFY=TRUE BY DEFAULT & PRODUCTION CONFIG VALIDATION ---
def test_p0_tls_verify_default_and_prod_config_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-placeholder")
    monkeypatch.delenv("OPENAI_TLS_VERIFY", raising=False)
    monkeypatch.delenv("PRODUCTION_MODE", raising=False)
    get_settings.cache_clear()
    try:
        s = get_settings()
        assert s.effective_tls_verify is True
        provider = OpenAIModelProvider()
        assert provider.tls_verify is True

        bad_prod = Settings(PRODUCTION_MODE=True, AUTH_SECRET_KEY="short", OPENAI_TLS_VERIFY=False)
        issues = bad_prod.validate_production_config()
        assert len(issues) == 2
    finally:
        get_settings.cache_clear()


# --- P0.3: RATE LIMITING (429) & DAILY AI BUDGET CAP (429, NO MOCK FALLBACK) ---
def test_p0_rate_limit_and_daily_ai_budget_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rate_limiter.reset()
    monkeypatch.setenv("AUTH_MODE", "disabled")
    monkeypatch.setenv("PRODUCTION_MODE", "false")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "100")
    monkeypatch.setenv("RATE_LIMIT_AI_CALLS_PER_MINUTE", "2")
    monkeypatch.setenv("DAILY_AI_BUDGET_USD", "0.004")
    get_settings.cache_clear()

    class CheapFakePaidProvider:
        is_mock = False
        model = "gpt-4.1-mini"

        async def analyze_image(self, **kwargs):
            return AssessmentOutput(
                detected_subject="cube",
                improvement_findings=[
                    VisualFinding(
                        finding_id="f-paid-1",
                        category="proportion",
                        observation="ratio slightly tall",
                        interpretation="check bounding box",
                        severity="medium",
                        confidence=0.82,
                    )
                ],
                skill_assessments=[
                    SkillAssessment(skill_id="proportion", score=0.62, confidence=0.82, evidence_finding_ids=["f-paid-1"])
                ],
                primary_improvement_id="f-paid-1",
            )

        async def generate_structured_text(self, **kwargs):
            return TeachingOutput(
                primary_improvement=FeedbackPoint(
                    finding_id="f-paid-1",
                    title="Ratio check",
                    explanation="Compare height vs width.",
                    practical_action="Draw bounding box.",
                ),
                exercise=Exercise(
                    title="Ratio box",
                    duration_minutes=10,
                    target_skill_ids=["proportion"],
                    steps=["Draw box."],
                    success_criteria=["Ratio matches."],
                ),
                assessment_finding_ids_used=["f-paid-1"],
            )

    try:
        client = _make_prod_client(tmp_path, db_name="budget.db", provider=CheapFakePaidProvider())
        client.post("/students", json={"student_id": "s-budget", "experience_level": "beginner"})
        up = client.post(
            "/drawings",
            data={"student_id": "s-budget", "task_description": "Cube", "student_intent": "3D"},
            files={"file": ("c.jpg", _make_jpeg_bytes("cube"), "image/jpeg")},
        )
        did = up.json()["drawing_id"]

        # Call 1 succeeds ($0.0031 <= $0.0040 budget)
        r1 = client.post(
            "/feedback",
            json={"request_id": "req-b1", "student_id": "s-budget", "drawing_id": did, "requested_categories": ["proportion"]},
        )
        assert r1.status_code == 200
        assert r1.json()["status"] == "success"

        # Call 2 blocked by daily budget cap ($0.0031 + $0.0031 > $0.0040)
        r2 = client.post(
            "/feedback",
            json={"request_id": "req-b2", "student_id": "s-budget", "drawing_id": did, "requested_categories": ["proportion"]},
        )
        assert r2.status_code == 429
        assert "daily_ai_budget_exceeded" in r2.json()["detail"]

        # Call 3 blocked by per-minute AI rate limit (>2 calls/min)
        r3 = client.post(
            "/feedback",
            json={"request_id": "req-b3", "student_id": "s-budget", "drawing_id": did, "requested_categories": ["proportion"]},
        )
        assert r3.status_code == 429
        assert r3.json()["detail"] == "rate_limit_exceeded"
        assert "Retry-After" in r3.headers
    finally:
        rate_limiter.reset()
        get_settings.cache_clear()


# --- P1.1: PILLOW JPEG PIXEL QUALITY & CHANGE DETECTION ---
def test_p1_pillow_jpeg_quality_and_change_detection() -> None:
    assert HAS_PILLOW is True

    ok_q = analyze_image_quality(_make_jpeg_bytes("cube"))
    assert ok_q.is_readable is True
    assert ok_q.status == "ok"
    assert ok_q.metrics_source == "pillow_pixels"

    blur_q = analyze_image_quality(_make_jpeg_bytes("blurry"))
    assert blur_q.is_readable is False
    assert blur_q.status == "blurry"

    dark_q = analyze_image_quality(_make_jpeg_bytes("dark"))
    assert dark_q.is_readable is False
    assert dark_q.status == "poor_lighting"

    occ_q = analyze_image_quality(_make_jpeg_bytes("occluded"))
    assert occ_q.is_readable is False
    assert occ_q.status == "occluded"

    diff_same = compute_frame_change_score(_make_jpeg_bytes("cube"), _make_jpeg_bytes("cube"))
    diff_changed = compute_frame_change_score(_make_jpeg_bytes("cube"), _make_jpeg_bytes("cube_v2"))
    assert diff_same == 0.0
    assert diff_changed > 0.15


# --- P1.2 & P2.1: SHARED FRAME STORE & SERVER STT ENDPOINT ---
def test_p1_frame_store_and_p2_server_stt_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rate_limiter.reset()
    monkeypatch.setenv("AUTH_MODE", "disabled")
    monkeypatch.setenv("PRODUCTION_MODE", "false")
    get_settings.cache_clear()
    try:
        store = InMemoryFrameStore(max_sessions=4)
        store.set_last_frame("s1", b"abc", ttl_seconds=60)
        assert store.get_last_frame("s1") == b"abc"
        store.clear("s1")
        assert store.get_last_frame("s1") is None

        client = _make_prod_client(tmp_path, db_name="stt.db")
        client.post("/students", json={"student_id": "s-stt", "experience_level": "beginner"})

        # Without consent -> 403
        s_nc = client.post(
            "/coaching/sessions",
            json={"student_id": "s-stt", "level": 3, "skill_id": "line_control", "media_consent_granted": False},
        ).json()
        r_forbid = client.post(
            f"/coaching/sessions/{s_nc['session_id']}/transcribe",
            files={"file": ("voice.webm", b"dummy-audio", "audio/webm")},
        )
        assert r_forbid.status_code == 403

        # With consent in mock mode -> clean unavailable notice (no fabricated transcript)
        s_ok = client.post(
            "/coaching/sessions",
            json={"student_id": "s-stt", "level": 3, "skill_id": "line_control", "media_consent_granted": True},
        ).json()
        r_stt = client.post(
            f"/coaching/sessions/{s_ok['session_id']}/transcribe",
            files={"file": ("voice.webm", b"dummy-audio", "audio/webm")},
        )
        assert r_stt.status_code == 200
        assert r_stt.json()["stt"]["status"] in ("unavailable", "provider_failed")
        assert r_stt.json()["stt"]["transcript"] == ""
    finally:
        get_settings.cache_clear()
