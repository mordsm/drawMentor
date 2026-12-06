from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from drawmentor.schemas.assessment import AssessmentOutput


class TeachingPreferences(BaseModel):
    max_feedback_points: int = Field(default=2, ge=1, le=2)
    detail_level: Literal["brief", "normal", "detailed"] = "brief"
    tone: Literal["encouraging", "direct", "gentle"] = "encouraging"
    response_language: Literal["hebrew", "english"] = "hebrew"
    exercise_duration_minutes: int = Field(default=10, ge=1, le=60)
    student_level: Literal["beginner", "intermediate", "advanced", "unknown"] = "unknown"


class TeachingInput(BaseModel):
    assessment: AssessmentOutput
    preferences: TeachingPreferences = Field(default_factory=TeachingPreferences)
    lesson_id: str | None = None
    attempt_number: int = 1
    repeated_difficulty_skills: list[str] = Field(default_factory=list)
    decision_context: dict | None = None


class FeedbackPoint(BaseModel):
    finding_id: str
    title: str
    explanation: str
    practical_action: str


class Exercise(BaseModel):
    title: str
    duration_minutes: int = Field(ge=1)
    target_skill_ids: list[str]
    steps: list[str]
    success_criteria: list[str]


class TeachingOutput(BaseModel):
    strength: FeedbackPoint | None = None
    primary_improvement: FeedbackPoint
    optional_additional_point: FeedbackPoint | None = None
    exercise: Exercise
    assessment_finding_ids_used: list[str]
    why_it_matters: str = ""
    observation_question: str = ""
    improvement_points_summary: list[str] = Field(default_factory=list)
    recommended_next_action: Literal[
        "advance",
        "practice_more",
        "alternative_explanation",
        "breakdown_task",
        "diagnostic_check",
    ] = "practice_more"
    alternative_explanation: str | None = None
    graduated_steps: list[str] = Field(default_factory=list)
    socratic_questions: list[str] = Field(default_factory=list)
    hints_before_solution: list[str] = Field(default_factory=list)
    understanding_check_question: str = ""
    decision_rationale: str = ""
    decision_rule_id: str | None = None
    svg_demonstration: dict | None = None
