from __future__ import annotations

from sqlalchemy.orm import Session

from drawmentor.db import models


class StudentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_or_update(
        self,
        *,
        student_id: str,
        display_name: str | None = None,
        experience_level: str,
        preferred_feedback_length: str,
        preferred_tone: str,
        learning_goals: list[str] | None = None,
        preferences: dict | None = None,
        privacy_consent: bool = True,
        current_week: int | None = None,
        current_lesson_id: str | None = None,
        learning_mode: str | None = None,
    ) -> models.Student:
        student = self.db.get(models.Student, student_id)
        if student is None:
            student = models.Student(
                id=student_id,
                current_week=current_week or 1,
                current_lesson_id=current_lesson_id or "w1_d1",
                learning_mode=learning_mode or "guided",
            )
            self.db.add(student)
        student.display_name = display_name
        student.experience_level = experience_level
        student.preferred_feedback_length = preferred_feedback_length
        student.preferred_tone = preferred_tone
        student.learning_goals = learning_goals or []
        student.preferences_json = preferences or {}
        student.privacy_consent = privacy_consent
        if current_week is not None:
            student.current_week = current_week
        elif not student.current_week:
            student.current_week = 1
        if current_lesson_id is not None:
            student.current_lesson_id = current_lesson_id
        elif not student.current_lesson_id:
            student.current_lesson_id = "w1_d1"
        if learning_mode is not None:
            student.learning_mode = learning_mode
        elif not student.learning_mode:
            student.learning_mode = "guided"
        self.db.commit()
        self.db.refresh(student)
        return student

    def update(self, student_id: str, changes: dict) -> models.Student | None:
        student = self.db.get(models.Student, student_id)
        if student is None:
            return None
        for field, value in changes.items():
            if value is not None:
                setattr(student, field, value)
        self.db.commit()
        self.db.refresh(student)
        return student

    def get(self, student_id: str) -> models.Student | None:
        return self.db.get(models.Student, student_id)
