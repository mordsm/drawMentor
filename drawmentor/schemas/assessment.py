from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ImageReference(BaseModel):
    image_id: str
    storage_url: str
    mime_type: str
    width: int | None = None
    height: int | None = None


class StudentSnapshot(BaseModel):
    experience_level: Literal["beginner", "intermediate", "advanced", "unknown"] = "unknown"
    preferred_medium: str | None = None
    previous_skill_scores: dict[str, float] = Field(default_factory=dict)
    previous_skill_history: dict[str, list[float]] = Field(default_factory=dict)


class AssessmentInput(BaseModel):
    drawing: ImageReference
    reference_image: ImageReference | None = None
    task_description: str
    student_intent: str | None = None
    light_source_position: str | None = None
    medium: str = "pencil"
    requested_categories: list[str] = Field(
        default_factory=lambda: ["proportion", "line_quality", "light_and_shadow"]
    )
    student: StudentSnapshot
    image_quality_hint: str | None = None
    lesson_id: str | None = None
    attempt_number: int = 1
    diagnosis_mode: Literal["initial_diagnostic", "ongoing", "step_check"] = "ongoing"
    step_goal: str | None = None
    previous_findings_summary: list[str] = Field(default_factory=list)
    image_local_path: str | None = None


class ImageRegion(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    width: float = Field(ge=0.0, le=1.0)
    height: float = Field(ge=0.0, le=1.0)


class VisualFinding(BaseModel):
    finding_id: str
    category: str
    observation: str
    interpretation: str
    severity: Literal["info", "low", "medium", "high"]
    confidence: float = Field(ge=0.0, le=1.0)
    region: ImageRegion | None = None
    evidence: list[str] = Field(default_factory=list)
    recurrence_type: Literal["one_off", "recurring", "unknown"] = "unknown"


class SkillAssessment(BaseModel):
    skill_id: str
    score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_finding_ids: list[str]


class AssessmentOutput(BaseModel):
    detected_subject: str | None = None
    strengths: list[VisualFinding] = Field(default_factory=list)
    improvement_findings: list[VisualFinding] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    skill_assessments: list[SkillAssessment] = Field(default_factory=list)
    primary_strength_id: str | None = None
    primary_improvement_id: str | None = None
    requires_clarification: bool = False
    clarification_question: str | None = None
    image_quality_status: Literal["ok", "blurry", "poor_lighting", "distorted_angle", "partial", "occluded"] = "ok"
    image_quality_issue: str | None = None
    image_quality_metrics: dict | None = None
    diagnosis_mode: Literal["initial_diagnostic", "ongoing", "step_check"] = "ongoing"
    model_provider_mode: Literal["openai", "mock"] = "mock"
    is_mock: bool = False
