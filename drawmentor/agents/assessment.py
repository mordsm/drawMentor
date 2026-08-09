from __future__ import annotations

from drawmentor.contracts import AgentRequest, AgentResponse
from drawmentor.model_provider import ModelProvider
from drawmentor.schemas.assessment import (
    AssessmentInput,
    AssessmentOutput,
    ImageRegion,
    SkillAssessment,
    VisualFinding,
)

SUPPORTED_CATEGORIES = {
    "proportion",
    "perspective",
    "line_quality",
    "light_and_shadow",
    "form",
}


class AssessmentAgent:
    name = "AssessmentAgent"

    def __init__(self, model_provider: ModelProvider) -> None:
        self.model_provider = model_provider

    async def execute(self, request: AgentRequest[AssessmentInput]) -> AgentResponse[AssessmentOutput]:
        if getattr(self.model_provider, "is_mock", False):
            output = build_mock_assessment(request.payload)
        else:
            output = await self.model_provider.analyze_image(
                system_prompt=build_assessment_system_prompt(),
                user_prompt=build_assessment_user_prompt(request.payload),
                image_url=request.payload.drawing.storage_url,
                output_schema=AssessmentOutput,
            )
        warnings = validate_assessment_output(output, request.payload)
        confidence = calculate_assessment_confidence(output)
        return AgentResponse(
            agent_name=self.name,
            status="success" if not warnings else "success_with_warnings",
            payload=output,
            confidence=confidence,
            warnings=warnings,
            evidence=[e for finding in output.strengths + output.improvement_findings for e in finding.evidence],
        )


def build_assessment_system_prompt() -> str:
    return (
        "You are an assessment agent for beginner drawing. Separate observation from "
        "interpretation, include evidence and confidence, and do not teach. If an intended "
        "light source is provided, use it as the source of truth and do not ask the student "
        "to clarify the light source position. For light and shadow, treat the image as a "
        "rotated/upright preview prepared by the student; reason from the stated light "
        "source and the visible cube faces. Flag uncertainty if orientation is still unclear."
    )


def build_assessment_user_prompt(payload: AssessmentInput) -> str:
    return (
        f"Task: {payload.task_description}\n"
        f"Intent: {payload.student_intent or 'unknown'}\n"
        f"Intended light source: {payload.light_source_position or 'unknown'}\n"
        f"Categories: {', '.join(payload.requested_categories)}"
    )


def build_mock_assessment(payload: AssessmentInput) -> AssessmentOutput:
    categories = [category for category in payload.requested_categories if category in SUPPORTED_CATEGORIES]
    if not categories:
        categories = ["line_quality"]
    if not payload.student_intent and "perspective" in categories:
        return AssessmentOutput(
            detected_subject="basic shape",
            strengths=[],
            improvement_findings=[],
            uncertainties=["Student intent is unclear for the perspective distortion."],
            skill_assessments=[],
            requires_clarification=True,
            clarification_question="Was the perspective distortion intentional?",
        )

    strength_category = "light_and_shadow" if "light_and_shadow" in categories else categories[0]
    improvement_category = "perspective" if "perspective" in categories else categories[-1]
    strengths = [
        VisualFinding(
            finding_id="finding-strength-1",
            category=strength_category,
            observation="The drawing separates the main subject from the background with readable value changes.",
            interpretation="The student is beginning to control visual hierarchy.",
            severity="info",
            confidence=0.82,
            evidence=["Visible contrast around the main form."],
        )
    ]
    improvements = [
        VisualFinding(
            finding_id="finding-improve-1",
            category=improvement_category,
            observation="Some edges and construction lines do not converge consistently.",
            interpretation="The basic structure would read more clearly with a steadier construction pass.",
            severity="medium",
            confidence=0.78,
            region=ImageRegion(x=0.2, y=0.2, width=0.6, height=0.6),
            evidence=["Opposing edges use slightly different angles.", "The far side appears wider than expected."],
        )
    ]
    skills = [
        SkillAssessment(
            skill_id=f"{strength_category}.basic",
            score=0.66,
            confidence=0.8,
            evidence_finding_ids=["finding-strength-1"],
        ),
        SkillAssessment(
            skill_id=f"{improvement_category}.basic",
            score=0.43,
            confidence=0.76,
            evidence_finding_ids=["finding-improve-1"],
        ),
    ]
    return AssessmentOutput(
        detected_subject="basic pencil drawing",
        strengths=strengths,
        improvement_findings=improvements[:5],
        uncertainties=[],
        skill_assessments=skills,
        primary_strength_id="finding-strength-1",
        primary_improvement_id="finding-improve-1",
    )


def validate_assessment_output(output: AssessmentOutput, input_payload: AssessmentInput) -> list[str]:
    warnings: list[str] = []
    findings = output.strengths + output.improvement_findings
    ids = [finding.finding_id for finding in findings]
    if len(ids) != len(set(ids)):
        warnings.append("Duplicate finding_id values.")
    if len(output.improvement_findings) > 5:
        warnings.append("Assessment returned more than five improvement findings.")
    requested = set(input_payload.requested_categories)
    for finding in findings:
        if finding.category not in requested and finding.category not in SUPPORTED_CATEGORIES:
            warnings.append(f"Unsupported category: {finding.category}")
        if not finding.evidence:
            warnings.append(f"Finding {finding.finding_id} has no evidence.")
    valid_ids = set(ids)
    for skill in output.skill_assessments:
        missing = set(skill.evidence_finding_ids) - valid_ids
        if missing:
            warnings.append(f"Skill {skill.skill_id} references unknown finding IDs: {sorted(missing)}")
    return warnings


def calculate_assessment_confidence(output: AssessmentOutput) -> float:
    findings = output.strengths + output.improvement_findings
    if not findings:
        return 0.35 if output.requires_clarification else 0.0
    return round(sum(finding.confidence for finding in findings) / len(findings), 2)
