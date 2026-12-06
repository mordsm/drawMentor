from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.db.models import Base, Drawing, Student, StudentSkillObservation
from drawmentor.db.session import get_db
from drawmentor.dependencies import get_image_storage
from drawmentor.main import create_app
from drawmentor.schemas.api import FeedbackRequest
from drawmentor.services.image_storage import LocalImageStorageService
from drawmentor.workflow import DrawingFeedbackWorkflow


def make_client(tmp_path: Path) -> TestClient:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    app = create_app(initialize_database=False)

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_storage():
        return LocalImageStorageService(root=tmp_path / "images", public_base_url="/images")

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_image_storage] = override_storage
    return TestClient(app)


def test_new_student_default_guided_onboarding(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    created = client.post(
        "/students",
        json={"student_id": "new-student", "experience_level": "beginner"},
    )
    assert created.status_code == 200
    body = created.json()
    assert body["current_week"] == 1
    assert body["current_lesson_id"] == "w1_d1"
    assert body["learning_mode"] == "guided"

    progress = client.get("/students/new-student/progress")
    assert progress.status_code == 200
    prog_data = progress.json()
    assert prog_data["current_week"] == 1
    assert prog_data["current_lesson_id"] == "w1_d1"
    assert prog_data["learning_mode"] == "guided"
    assert prog_data["active_lesson"]["lesson_id"] == "w1_d1"


def test_week1_lesson1_zero_experience_content(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    res = client.get("/curriculum/lessons/w1_d1")
    assert res.status_code == 200
    lesson = res.json()
    assert lesson["week_number"] == 1
    assert lesson["day_number"] == 1
    assert "אחיזת עיפרון" in lesson["title"]
    assert "התבוננות" in lesson["stages"]["practice"]["what_to_draw"]


def test_all_lessons_contain_5_stages_and_visual_demos(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    res = client.get("/curriculum")
    assert res.status_code == 200
    data = res.json()
    assert data["weeks_count"] == 12
    assert len(data["weeks"]) == 12
    assert len(data["lessons"]) == 60  # 12 weeks * 5 days

    for lesson in data["lessons"]:
        stages = lesson["stages"]
        assert set(stages.keys()) == {"warmup", "demo", "practice", "feedback", "decision"}
        vm = lesson["visual_materials"]
        assert "final_product" in vm
        assert "step_by_step" in vm and len(vm["step_by_step"]) >= 3
        assert "common_mistake" in vm
        assert "correction_demo" in vm


def test_specific_feedback_structure(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post("/students", json={"student_id": "s-fb", "experience_level": "beginner"})
    upload = client.post(
        "/drawings",
        data={
            "student_id": "s-fb",
            "task_description": "צייר כוס עם אליפסה עליונה ובסיס.",
            "student_intent": "רציתי שהכוס תיראה סימטרית.",
            "lesson_id": "w1_d5",
        },
        files={"file": ("cup.jpg", b"cup-image-bytes", "image/jpeg")},
    )
    assert upload.status_code == 200
    drawing_id = upload.json()["drawing_id"]

    fb = client.post(
        "/feedback",
        json={
            "request_id": "req-fb-1",
            "student_id": "s-fb",
            "drawing_id": drawing_id,
            "response_language": "hebrew",
            "requested_categories": ["proportion", "form", "line_quality"],
            "lesson_id": "w1_d5",
        },
    )
    assert fb.status_code == 200
    body = fb.json()
    assert body["status"] == "success"
    teaching = body["teaching"]
    assert teaching["strength"] is not None
    assert teaching["primary_improvement"] is not None
    assert teaching["why_it_matters"]
    assert teaching["observation_question"]
    assert 1 <= len(teaching["improvement_points_summary"]) <= 3


def test_upload_revised_drawing_attempt_and_comparison(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post("/students", json={"student_id": "s-rev", "experience_level": "beginner"})

    first = client.post(
        "/drawings",
        data={
            "student_id": "s-rev",
            "task_description": "צייר כוס.",
            "lesson_id": "w1_d5",
        },
        files={"file": ("cup1.jpg", b"original-drawing-bytes", "image/jpeg")},
    )
    assert first.status_code == 200
    first_id = first.json()["drawing_id"]
    assert first.json()["attempt_number"] == 1
    assert first.json()["is_baseline"] is True

    second = client.post(
        "/drawings",
        data={
            "student_id": "s-rev",
            "task_description": "צייר כוס מתוקנת.",
            "lesson_id": "w1_d5",
            "parent_drawing_id": first_id,
        },
        files={"file": ("cup2.jpg", b"revised-drawing-bytes", "image/jpeg")},
    )
    assert second.status_code == 200
    assert second.json()["parent_drawing_id"] == first_id
    assert second.json()["attempt_number"] == 2

    prog = client.get("/students/s-rev/progress").json()
    assert len(prog["comparison_pairs"]) >= 1
    pair = prog["comparison_pairs"][0]
    assert pair["earlier"]["drawing_id"] == first_id
    assert pair["later"]["drawing_id"] == second.json()["drawing_id"]


def test_progression_recommendation_and_manual_override(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post("/students", json={"student_id": "s-prog", "experience_level": "beginner"})

    practice_res = client.post(
        "/students/s-prog/lesson-decision",
        json={"lesson_id": "w1_d1", "action": "practice_more"},
    )
    assert practice_res.status_code == 200
    assert practice_res.json()["current_lesson_id"] == "w1_d1"

    override_res = client.post(
        "/students/s-prog/lesson-decision",
        json={"lesson_id": "w1_d1", "action": "manual_override"},
    )
    assert override_res.status_code == 200
    assert override_res.json()["current_lesson_id"] == "w1_d2"
    assert override_res.json()["manual_override_used"] is True
    assert override_res.json()["teacher_recommendation"] == "practice_more"


def test_learning_modes_switch(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post("/students", json={"student_id": "s-mode", "experience_level": "beginner"})

    for mode in ("free_practice", "personal_challenge", "guided"):
        res = client.post(
            "/students/s-mode/mode",
            json={"learning_mode": mode, "selected_lesson_id": "w1_d3"},
        )
        assert res.status_code == 200
        assert res.json()["learning_mode"] == mode
        assert res.json()["current_lesson_id"] == "w1_d3"


def test_blurry_or_distorted_image_requests_retake(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post("/students", json={"student_id": "s-blur", "experience_level": "beginner"})
    upload = client.post(
        "/drawings",
        data={
            "student_id": "s-blur",
            "task_description": "צייר קובייה.",
        },
        files={"file": ("blur.jpg", b"blurry-bytes", "image/jpeg")},
    )
    drawing_id = upload.json()["drawing_id"]

    fb = client.post(
        "/feedback",
        json={
            "request_id": "req-blur",
            "student_id": "s-blur",
            "drawing_id": drawing_id,
            "image_quality_hint": "blurry",
        },
    )
    assert fb.status_code == 200
    body = fb.json()
    assert body["status"] == "clarification_required"
    assert body["assessment"]["image_quality_status"] == "blurry"
    assert body["teaching"] is None
    assert "צלם שוב" in body["clarification_question"]


def test_partial_drawing_handling(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post("/students", json={"student_id": "s-part", "experience_level": "beginner"})
    upload = client.post(
        "/drawings",
        data={
            "student_id": "s-part",
            "task_description": "ציור חלקי של כוס — רק התחלתי את הציר.",
        },
        files={"file": ("part.jpg", b"partial-bytes", "image/jpeg")},
    )
    drawing_id = upload.json()["drawing_id"]

    fb = client.post(
        "/feedback",
        json={
            "request_id": "req-part",
            "student_id": "s-part",
            "drawing_id": drawing_id,
            "image_quality_hint": "partial",
        },
    )
    assert fb.status_code == 200
    body = fb.json()
    assert body["status"] == "success"
    assert body["assessment"]["image_quality_status"] == "partial"
    assert any("חלקי" in u for u in body["assessment"]["uncertainties"])


def test_repeated_difficulty_triggers_alternative_explanation() -> None:
    asyncio.run(async_repeated_difficulty_triggers_alternative_explanation())


async def async_repeated_difficulty_triggers_alternative_explanation() -> None:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    db.add(Student(id="s-struggle", experience_level="beginner"))
    db.add(
        Drawing(
            id="d-1",
            student_id="s-struggle",
            image_path="data/images/d-1.jpg",
            storage_url="/images/d-1.jpg",
            mime_type="image/jpeg",
            task_description="Draw ellipses",
            student_intent="Symmetric ellipse",
            attempt_number=2,
        )
    )
    db.add(
        StudentSkillObservation(
            id="obs-1",
            student_id="s-struggle",
            drawing_id="d-1",
            skill_id="form.basic",
            score=0.40,
            confidence=0.8,
            evidence_finding_ids=["f1"],
        )
    )
    db.add(
        StudentSkillObservation(
            id="obs-2",
            student_id="s-struggle",
            drawing_id="d-1",
            skill_id="form.basic",
            score=0.42,
            confidence=0.8,
            evidence_finding_ids=["f1"],
        )
    )
    db.commit()

    from drawmentor.model_provider import MockModelProvider

    workflow = DrawingFeedbackWorkflow(
        db=db,
        assessment_agent=AssessmentAgent(MockModelProvider()),
        teaching_agent=TeachingAgent(MockModelProvider()),
    )
    res = await workflow.run(
        FeedbackRequest(
            request_id="req-struggle",
            student_id="s-struggle",
            drawing_id="d-1",
            requested_categories=["form"],
        )
    )
    assert res.status == "success"
    assert res.teaching is not None
    assert res.teaching.recommended_next_action == "alternative_explanation"
    assert res.teaching.alternative_explanation


def test_ai_service_failure_graceful_fallback() -> None:
    asyncio.run(async_ai_service_failure_graceful_fallback())


class FailingProvider:
    is_mock = False

    async def analyze_image(self, **kwargs):
        raise RuntimeError("Simulated OpenAI network timeout")

    async def generate_structured_text(self, **kwargs):
        raise RuntimeError("Simulated OpenAI network timeout")


async def async_ai_service_failure_graceful_fallback() -> None:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    db.add(Student(id="s-fail", experience_level="beginner"))
    db.add(
        Drawing(
            id="d-fail",
            student_id="s-fail",
            image_path="data/images/d-fail.jpg",
            storage_url="/images/d-fail.jpg",
            mime_type="image/jpeg",
            task_description="Draw a cube",
            student_intent="3D cube",
        )
    )
    db.commit()

    workflow = DrawingFeedbackWorkflow(
        db=db,
        assessment_agent=AssessmentAgent(FailingProvider()),
        teaching_agent=TeachingAgent(FailingProvider()),
    )
    res = await workflow.run(
        FeedbackRequest(
            request_id="req-fail-fallback",
            student_id="s-fail",
            drawing_id="d-fail",
            requested_categories=["form", "line_quality"],
        )
    )
    assert res.status == "provider_failed"
    assert res.assessment is None
    assert res.teaching is None
    assert res.provider_error is not None
    assert res.is_mock is False
    assert any("provider_call_failed" in w for w in res.warnings)


def test_original_image_preserved_untouched(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post("/students", json={"student_id": "s-orig", "experience_level": "beginner"})
    raw_bytes = b"\xff\xd8\xff\xe0ORIGINAL-IMAGE-BYTES-DO-NOT-MUTATE"
    upload = client.post(
        "/drawings",
        data={"student_id": "s-orig", "task_description": "Draw lines"},
        files={"file": ("orig.jpg", raw_bytes, "image/jpeg")},
    )
    assert upload.status_code == 200
    drawing_id = upload.json()["drawing_id"]

    client.post(
        "/feedback",
        json={"request_id": "req-orig", "student_id": "s-orig", "drawing_id": drawing_id},
    )
    saved_files = list((tmp_path / "images").glob("*"))
    assert len(saved_files) == 1
    assert saved_files[0].read_bytes() == raw_bytes
