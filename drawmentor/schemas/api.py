from __future__ import annotations

from pydantic import BaseModel, Field

from drawmentor.schemas.assessment import AssessmentOutput
from drawmentor.schemas.teaching import TeachingOutput


class CreateStudentRequest(BaseModel):
    student_id: str
    display_name: str | None = None
    experience_level: str = "unknown"
    preferred_feedback_length: str = "brief"
    preferred_tone: str = "encouraging"
    learning_goals: list[str] = Field(default_factory=list)
    preferences: dict = Field(default_factory=dict)
    privacy_consent: bool = True
    current_week: int = 1
    current_lesson_id: str = "w1_d1"
    learning_mode: str = "guided"


class UpdateStudentRequest(BaseModel):
    display_name: str | None = None
    experience_level: str | None = None
    preferred_feedback_length: str | None = None
    preferred_tone: str | None = None
    learning_goals: list[str] | None = None
    preferences: dict | None = None
    privacy_consent: bool | None = None
    current_week: int | None = None
    current_lesson_id: str | None = None
    learning_mode: str | None = None


class StudentResponse(BaseModel):
    student_id: str
    display_name: str | None = None
    experience_level: str
    preferred_feedback_length: str
    preferred_tone: str
    learning_goals: list[str] = Field(default_factory=list)
    preferences: dict = Field(default_factory=dict)
    privacy_consent: bool = True
    current_week: int = 1
    current_lesson_id: str = "w1_d1"
    learning_mode: str = "guided"


class DrawingResponse(BaseModel):
    drawing_id: str
    student_id: str
    storage_url: str
    mime_type: str
    task_description: str | None = None
    student_intent: str | None = None
    medium: str | None = None
    preprocessing_metadata: dict | None = None
    lesson_id: str | None = None
    lesson_stage: str | None = None
    parent_drawing_id: str | None = None
    attempt_number: int = 1
    is_baseline: bool = False
    created_at: str | None = None


class FeedbackRequest(BaseModel):
    request_id: str
    student_id: str
    drawing_id: str
    task_description: str | None = None
    student_intent: str | None = None
    light_source_position: str | None = None
    response_language: str = "hebrew"
    requested_categories: list[str] = Field(
        default_factory=lambda: ["proportion", "line_quality", "light_and_shadow"]
    )
    lesson_id: str | None = None
    image_quality_hint: str | None = None
    diagnosis_mode: str = "ongoing"
    practice_duration_seconds: int | None = None


class FeedbackResponse(BaseModel):
    request_id: str
    trace_id: str
    status: str
    model_provider: str = "mock"
    is_mock: bool = False
    model_name: str | None = None
    provider_error: str | None = None
    assessment: AssessmentOutput | None = None
    teaching: TeachingOutput | None = None
    decision: dict | None = None
    svg_demonstration: dict | None = None
    clarification_question: str | None = None
    warnings: list[str] = Field(default_factory=list)


class FeedbackHistoryItem(BaseModel):
    request_id: str
    assessment_id: str | None = None
    teaching_feedback_id: str | None = None
    status: str
    confidence: float | None = None


class SkillProgressItem(BaseModel):
    skill_id: str
    observation_count: int
    latest_score: float
    latest_confidence: float
    average_score: float
    rubric_level: int = 0
    rubric_label_he: str = "טרם נרכשה"


class LessonDecisionRequest(BaseModel):
    lesson_id: str
    action: str  # "advance", "practice_more", "alternative_explanation", "manual_override"
    target_lesson_id: str | None = None


class LearningModeRequest(BaseModel):
    learning_mode: str  # "guided", "free_practice", "personal_challenge"
    selected_skill_id: str | None = None
    selected_lesson_id: str | None = None
