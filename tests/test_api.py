from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from drawmentor.db.models import Base
from drawmentor.db.session import get_db
from drawmentor.main import create_app
from drawmentor.services.image_storage import LocalImageStorageService
from drawmentor.dependencies import get_image_storage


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


def test_api_create_upload_feedback_flow(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    student = client.post(
        "/students",
        json={
            "student_id": "student-api",
            "display_name": "Demo Student",
            "experience_level": "beginner",
            "preferred_feedback_length": "brief",
            "preferred_tone": "encouraging",
            "learning_goals": ["perspective", "shading"],
            "preferences": {"workspace_language": "he"},
        },
    )
    assert student.status_code == 200
    assert student.json()["display_name"] == "Demo Student"
    assert student.json()["learning_goals"] == ["perspective", "shading"]

    loaded_student = client.get("/students/student-api")
    assert loaded_student.status_code == 200
    assert loaded_student.json()["preferences"]["workspace_language"] == "he"

    updated_student = client.patch(
        "/students/student-api",
        json={"display_name": "Updated Student", "privacy_consent": False},
    )
    assert updated_student.status_code == 200
    assert updated_student.json()["display_name"] == "Updated Student"
    assert updated_student.json()["privacy_consent"] is False

    drawing = client.post(
        "/drawings",
        data={
            "student_id": "student-api",
            "task_description": "Draw a cube.",
            "student_intent": "I wanted it to look 3D.",
            "medium": "pencil",
            "preprocessing_metadata": json.dumps(
                {
                    "rotation_degrees": 90,
                    "contrast_percent": 110,
                    "response_language": "hebrew",
                    "light_source_position": "upper left front",
                    "feedback_focus": ["perspective", "light_and_shadow"],
                    "processed_before_analysis": True,
                }
            ),
        },
        files={"file": ("cube.jpg", b"fake-image-bytes", "image/jpeg")},
    )
    assert drawing.status_code == 200
    drawing_id = drawing.json()["drawing_id"]

    feedback = client.post(
        "/feedback",
        json={
            "request_id": "req-api",
            "student_id": "student-api",
            "drawing_id": drawing_id,
            "requested_categories": ["perspective", "light_and_shadow"],
        },
    )
    assert feedback.status_code == 200
    body = feedback.json()
    assert body["status"] == "success"
    assert body["assessment"]
    assert body["teaching"]

    drawings = client.get("/students/student-api/drawings")
    assert drawings.status_code == 200
    assert drawings.json()[0]["drawing_id"] == drawing_id
    assert drawings.json()[0]["preprocessing_metadata"]["rotation_degrees"] == 90

    feedback_history = client.get("/students/student-api/feedback")
    assert feedback_history.status_code == 200
    assert feedback_history.json()[0]["request_id"] == "req-api"
    assert feedback_history.json()[0]["status"] == "success"

    skills = client.get("/students/student-api/skills")
    assert skills.status_code == 200
    assert {item["skill_id"] for item in skills.json()}


def test_frontend_assets_load(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    page = client.get("/")
    students_page = client.get("/students.html")
    script = client.get("/static/app.js")
    student_script = client.get("/static/student.js")

    assert page.status_code == 200
    assert students_page.status_code == 200
    assert "drawMentor" in page.text
    assert "student-summary" in page.text
    assert "student-form" in page.text
    assert "hidden" in page.text
    assert "student-intake-form" in students_page.text
    assert "מקור אור" in page.text
    assert 'lang="he"' in page.text
    assert 'id="toggle-overlay"' in page.text
    assert 'class="visual-guide"' in page.text
    assert script.status_code == 200
    assert student_script.status_code == 200
    assert "light_source_position" in script.text
    assert "response_language" in script.text
    assert "preprocessing_metadata" in script.text
    assert "Feedback focus" in script.text
    assert "visualGuide" in script.text
    assert "drawmentor-language" in script.text
    assert "drawmentor-student-id" in script.text
    assert "learning_goals" in student_script.text
    assert "compass" not in script.text.lower()


def test_api_upload_rejects_missing_student(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    response = client.post(
        "/drawings",
        data={
            "student_id": "missing",
            "task_description": "Draw a cube.",
            "medium": "pencil",
        },
        files={"file": ("cube.jpg", b"fake-image-bytes", "image/jpeg")},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "student_not_found"


def test_api_upload_rejects_invalid_files(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    client.post(
        "/students",
        json={
            "student_id": "student-api",
            "experience_level": "beginner",
            "preferred_feedback_length": "brief",
            "preferred_tone": "encouraging",
        },
    )

    empty_file = client.post(
        "/drawings",
        data={
            "student_id": "student-api",
            "task_description": "Draw a cube.",
            "medium": "pencil",
        },
        files={"file": ("cube.jpg", b"", "image/jpeg")},
    )
    text_file = client.post(
        "/drawings",
        data={
            "student_id": "student-api",
            "task_description": "Draw a cube.",
            "medium": "pencil",
        },
        files={"file": ("cube.txt", b"not-image", "text/plain")},
    )

    assert empty_file.status_code == 400
    assert empty_file.json()["detail"] == "empty_file"
    assert text_file.status_code == 415
    assert text_file.json()["detail"] == "unsupported_image_type"


def test_api_history_rejects_missing_student(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    assert client.get("/students/missing").status_code == 404
    assert client.patch("/students/missing", json={"display_name": "Nobody"}).status_code == 404
    assert client.get("/students/missing/drawings").status_code == 404
    assert client.get("/students/missing/feedback").status_code == 404
    assert client.get("/students/missing/skills").status_code == 404
