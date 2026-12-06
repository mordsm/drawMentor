from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from drawmentor.config import get_settings
from drawmentor.db.models import Base
from drawmentor.db.session import get_db
from drawmentor.dependencies import get_image_storage, get_model_provider
from drawmentor.main import create_app
from drawmentor.model_provider import OpenAIModelProvider
from drawmentor.services.image_storage import LocalImageStorageService
from tests.test_tutor_acceptance import make_cube_drawing_png, make_synthetic_png


def _make_broken_diverging_sketch_png() -> bytes:
    """Visibly distinct drawing: slanted crooked box with diverging top/bottom edges & heavy left shadow."""
    def px(x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
        bg = (244, 240, 232)
        # Heavy dark shading mistakenly on the LEFT side (contradicting upper-left light)
        if 20 <= x <= 78 and 50 <= y <= 145:
            return (45, 45, 45)
        # Crooked diverging lines going outward
        if 78 <= x <= 148 and abs((y - 52) + int((x - 78) * 0.35)) <= 2:
            return (20, 20, 20)
        if 78 <= x <= 148 and abs((y - 142) - int((x - 78) * 0.30)) <= 2:
            return (20, 20, 20)
        return bg

    return make_synthetic_png(160, 160, px)


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_OPENAI_TESTS") != "1",
    reason="Opt-in live OpenAI integration test. Set RUN_LIVE_OPENAI_TESTS=1 to run against live API.",
)
def test_live_openai_distinct_drawings_and_voice_qa_latency(tmp_path: Path) -> None:
    settings = get_settings()
    if not settings.openai_api_key:
        pytest.skip("OPENAI_API_KEY not configured in environment.")

    engine = create_engine(f"sqlite:///{tmp_path / 'live.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    storage = LocalImageStorageService(tmp_path / "images", "/images")
    provider = OpenAIModelProvider()

    app = create_app(initialize_database=False)

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_image_storage] = lambda: storage
    app.dependency_overrides[get_model_provider] = lambda: provider
    client = TestClient(app)

    client.post("/students", json={"student_id": "s-live", "experience_level": "beginner"})

    results = []
    latencies_ms = []
    drawings_spec = [
        ("clean_cube.png", make_cube_drawing_png(1), "צייר קובייה בפרספקטיבה של נקודת מגוז אחת"),
        ("broken_shadow.png", _make_broken_diverging_sketch_png(), "צייר קובייה בפרספקטיבה עם אור משמאל למעלה וצל ימינה"),
    ]
    for idx, (fname, img_bytes, task) in enumerate(drawings_spec, start=1):
        up = client.post(
            "/drawings",
            data={"student_id": "s-live", "task_description": task, "student_intent": "תרגול פרספקטיבה ואור וצל"},
            files={"file": (fname, img_bytes, "image/png")},
        )
        assert up.status_code == 200
        did = up.json()["drawing_id"]

        t0 = time.perf_counter()
        fb = client.post(
            "/feedback",
            json={
                "request_id": f"req-live-{idx}",
                "student_id": "s-live",
                "drawing_id": did,
                "light_source_position": "מלמעלה משמאל ומקדימה",
                "requested_categories": ["perspective.one_point", "light_and_shadow"],
            },
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        latencies_ms.append(elapsed_ms)
        assert fb.status_code == 200
        body = fb.json()
        assert body["model_provider"] == "openai"
        assert body["is_mock"] is False
        assert body["status"] in ("success", "clarification_required")
        results.append(body)

    # Verify the two distinct drawings produced distinct real observations/subjects
    obs0 = str(results[0].get("assessment", {}))
    obs1 = str(results[1].get("assessment", {}))
    assert obs0 != obs1

    # Verify real OpenAI Level 3 contextual voice Q&A latency & response
    sess = client.post(
        "/coaching/sessions",
        json={
            "student_id": "s-live",
            "level": 3,
            "skill_id": "perspective.one_point",
            "media_consent_granted": True,
        },
    ).json()
    t_qa = time.perf_counter()
    qa = client.post(
        f"/coaching/sessions/{sess['session_id']}/question",
        json={"question_text": "לאן קווי העומק של הקובייה צריכים להתכנס?", "input_mode": "voice"},
    )
    qa_ms = round((time.perf_counter() - t_qa) * 1000.0, 1)
    assert qa.status_code == 200
    qa_body = qa.json()
    assert qa_body["status"] == "success"
    assert qa_body["is_mock"] is False
    assert len(qa_body["answer_he"]) > 15

    print(f"LIVE_OPENAI_DRAWING_LATENCIES_MS={latencies_ms} LIVE_VOICE_QA_MS={qa_ms}")
