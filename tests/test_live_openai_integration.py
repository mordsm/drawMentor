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
from tests.test_tutor_acceptance import make_cube_drawing_png


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_OPENAI_TESTS") != "1",
    reason="Opt-in live OpenAI integration test. Set RUN_LIVE_OPENAI_TESTS=1 to run against live API.",
)
def test_live_openai_distinct_drawings_and_latency(tmp_path: Path) -> None:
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
    for variant, task in [
        (1, "צייר קובייה בפרספקטיבה של נקודת מגוז אחת"),
        (2, "צייר קובייה עם קו אופק והצללת צד ימין תחת מקור אור משמאל למעלה"),
    ]:
        up = client.post(
            "/drawings",
            data={"student_id": "s-live", "task_description": task, "student_intent": "תרגול תלת-ממד"},
            files={"file": (f"live_{variant}.png", make_cube_drawing_png(variant), "image/png")},
        )
        assert up.status_code == 200
        did = up.json()["drawing_id"]

        t0 = time.perf_counter()
        fb = client.post(
            "/feedback",
            json={
                "request_id": f"req-live-{variant}",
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

    print(f"LIVE_OPENAI_LATENCIES_MS={latencies_ms}")
    assert any(r["assessment"] is not None for r in results)
