from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from drawmentor.config import get_settings
from drawmentor.db.models import Base

engine = create_engine(
    get_settings().database_url,
    connect_args={"check_same_thread": False} if get_settings().database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_compat_columns()


def _ensure_sqlite_compat_columns() -> None:
    if not get_settings().database_url.startswith("sqlite"):
        return
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    if "drawings" not in tables:
        return
    with engine.begin() as connection:
        drawing_columns = {column["name"] for column in inspector.get_columns("drawings")}
        drawing_additions = {
            "metadata_json": "ALTER TABLE drawings ADD COLUMN metadata_json JSON",
            "lesson_id": "ALTER TABLE drawings ADD COLUMN lesson_id VARCHAR(64)",
            "lesson_stage": "ALTER TABLE drawings ADD COLUMN lesson_stage VARCHAR(32)",
            "parent_drawing_id": "ALTER TABLE drawings ADD COLUMN parent_drawing_id VARCHAR(64)",
            "attempt_number": "ALTER TABLE drawings ADD COLUMN attempt_number INTEGER DEFAULT 1",
            "is_baseline": "ALTER TABLE drawings ADD COLUMN is_baseline BOOLEAN DEFAULT 0",
        }
        for column, statement in drawing_additions.items():
            if column not in drawing_columns:
                connection.execute(text(statement))
        if "students" not in tables:
            return
        student_columns = {column["name"] for column in inspector.get_columns("students")}
        additions = {
            "display_name": "ALTER TABLE students ADD COLUMN display_name VARCHAR(128)",
            "learning_goals": "ALTER TABLE students ADD COLUMN learning_goals JSON",
            "preferences_json": "ALTER TABLE students ADD COLUMN preferences_json JSON",
            "privacy_consent": "ALTER TABLE students ADD COLUMN privacy_consent BOOLEAN DEFAULT 1",
            "current_week": "ALTER TABLE students ADD COLUMN current_week INTEGER DEFAULT 1",
            "current_lesson_id": "ALTER TABLE students ADD COLUMN current_lesson_id VARCHAR(64) DEFAULT 'w1_d1'",
            "learning_mode": "ALTER TABLE students ADD COLUMN learning_mode VARCHAR(32) DEFAULT 'guided'",
            "updated_at": "ALTER TABLE students ADD COLUMN updated_at DATETIME",
        }
        for column, statement in additions.items():
            if column not in student_columns:
                connection.execute(text(statement))


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
