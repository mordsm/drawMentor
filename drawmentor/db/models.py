from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Student(Base):
    __tablename__ = "students"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(String(128))
    experience_level: Mapped[str] = mapped_column(String(32), default="unknown")
    preferred_feedback_length: Mapped[str] = mapped_column(String(32), default="brief")
    preferred_tone: Mapped[str] = mapped_column(String(32), default="encouraging")
    learning_goals: Mapped[list[str]] = mapped_column(JSON, default=list)
    preferences_json: Mapped[dict] = mapped_column(JSON, default=dict)
    privacy_consent: Mapped[bool] = mapped_column(Boolean, default=True)
    current_week: Mapped[int] = mapped_column(Integer, default=1)
    current_lesson_id: Mapped[str] = mapped_column(String(64), default="w1_d1")
    learning_mode: Mapped[str] = mapped_column(String(32), default="guided")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    drawings: Mapped[list[Drawing]] = relationship(back_populates="student")


class Drawing(Base):
    __tablename__ = "drawings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    image_path: Mapped[str] = mapped_column(String(512), nullable=False)
    storage_url: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    task_description: Mapped[str] = mapped_column(Text, nullable=False)
    student_intent: Mapped[str | None] = mapped_column(Text)
    medium: Mapped[str] = mapped_column(String(64), default="pencil")
    metadata_json: Mapped[dict | None] = mapped_column(JSON)
    lesson_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lesson_stage: Mapped[str | None] = mapped_column(String(32), nullable=True)
    parent_drawing_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1)
    is_baseline: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    student: Mapped[Student] = relationship(back_populates="drawings")


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    drawing_id: Mapped[str] = mapped_column(ForeignKey("drawings.id"), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class TeachingFeedback(Base):
    __tablename__ = "teaching_feedback"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("assessments.id"), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class StudentSkillObservation(Base):
    __tablename__ = "student_skill_observations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    drawing_id: Mapped[str] = mapped_column(ForeignKey("drawings.id"), nullable=False)
    skill_id: Mapped[str] = mapped_column(String(128), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    evidence_finding_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class StudentLessonProgress(Base):
    __tablename__ = "student_lesson_progress"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    lesson_id: Mapped[str] = mapped_column(String(64), nullable=False)
    week_number: Mapped[int] = mapped_column(Integer, default=1)
    day_number: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(32), default="in_progress")
    current_stage: Mapped[str] = mapped_column(String(32), default="warmup")
    attempts_count: Mapped[int] = mapped_column(Integer, default=0)
    best_rubric_level: Mapped[int] = mapped_column(Integer, default=0)
    teacher_decision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    manual_override_used: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
