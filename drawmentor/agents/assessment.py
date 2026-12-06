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
        "interpretation, include evidence and confidence, and do not teach. "
        "First check image quality (blurry, poor_lighting, distorted_angle, or partial drawing): "
        "if the photo is too blurry, dark, or taken from a severely angled camera perspective "
        "that distorts proportions, set requires_clarification=true, image_quality_status accordingly, "
        "and ask for a clearer upright photo before grading. "
        "Identify up to 3 specific improvement findings and choose 1 primary_improvement_id. "
        "Provide normalized ImageRegion coordinates (x, y, width, height in 0..1) for visual overlay markers. "
        "If an intended light source is provided, use it as the source of truth and do not ask the student "
        "to clarify the light source position. For light and shadow, treat the image as a "
        "rotated/upright preview prepared by the student; reason from the stated light "
        "source and the visible cube faces. Flag uncertainty if orientation is still unclear."
    )


def build_assessment_user_prompt(payload: AssessmentInput) -> str:
    return (
        f"Task: {payload.task_description}\n"
        f"Intent: {payload.student_intent or 'unknown'}\n"
        f"Intended light source: {payload.light_source_position or 'unknown'}\n"
        f"Lesson ID: {payload.lesson_id or 'general'}\n"
        f"Attempt number: {payload.attempt_number}\n"
        f"Categories: {', '.join(payload.requested_categories)}"
    )


def build_mock_assessment(payload: AssessmentInput) -> AssessmentOutput:
    categories = [category for category in payload.requested_categories if category in SUPPORTED_CATEGORIES]
    if not categories:
        categories = ["line_quality"]

    quality_hint = (payload.image_quality_hint or "").lower().strip()
    combined_text = f"{payload.task_description} {payload.student_intent or ''} {quality_hint}".lower()
    if quality_hint in {"blurry", "poor_lighting", "distorted_angle"} or any(
        token in combined_text for token in ["מטושטש", "blurry", "זווית מצלמה מעוותת", "distorted camera angle", "חשוך מדי"]
    ):
        status_val = "distorted_angle" if ("זווית" in combined_text or "angle" in combined_text or quality_hint == "distorted_angle") else (
            "poor_lighting" if ("חשוך" in combined_text or quality_hint == "poor_lighting") else "blurry"
        )
        return AssessmentOutput(
            detected_subject="unreadable or distorted photo",
            strengths=[],
            improvement_findings=[],
            uncertainties=["צילום הציור מטושטש או מצולם מזווית משופעת שמעוותת את הפרופורציות."],
            skill_assessments=[],
            requires_clarification=True,
            clarification_question="הצילום מעט מטושטש או מצולם מזווית אלכסונית. אנא צלם שוב מלמעלה (במקביל לדף) ובתאורה טובה לפני מתן ציון.",
            image_quality_status=status_val,
            image_quality_issue="איכות הצילום או זווית המצלמה אינן מאפשרות הערכה מדויקת.",
        )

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

    is_partial = quality_hint == "partial" or any(token in combined_text for token in ["ציור חלקי", "partial drawing", "לא סיימתי", "רק התחלתי"])
    strength_category = "light_and_shadow" if "light_and_shadow" in categories else categories[0]
    improvement_category = "perspective" if "perspective" in categories else categories[-1]
    secondary_category = "proportion" if "proportion" in categories else ("line_quality" if "line_quality" in categories else improvement_category)

    strengths = [
        VisualFinding(
            finding_id="finding-strength-1",
            category=strength_category,
            observation="ציירת את צורת הבסיס וקווי ההתחלה באופן ברור וקריא על הדף.",
            interpretation="ניכרת התחלה טובה של שליטה בלחץ העיפרון והפרדת הצורה מהרקע.",
            severity="info",
            confidence=0.84,
            region=ImageRegion(x=0.18, y=0.15, width=0.64, height=0.28),
            evidence=["Visible contrast around the main form.", "Clear initial construction strokes."],
        )
    ]
    improvements = [
        VisualFinding(
            finding_id="finding-improve-1",
            category=improvement_category,
            observation="הפתח העליון והדפנות אינם שומרים על יחס וסימטריה אחידים סביב ציר האמצע.",
            interpretation="יישור הקווים והרחבת האליפסה העליונה ישפרו מיד את תחושת התלת-ממד והדיוק.",
            severity="medium",
            confidence=0.80,
            region=ImageRegion(x=0.22, y=0.20, width=0.56, height=0.52),
            evidence=["Opposing edges use slightly different angles.", "The far side appears wider than expected."],
        ),
        VisualFinding(
            finding_id="finding-improve-2",
            category=secondary_category,
            observation="בסיס הצורה נראה מעט שטוח ביחס לפתח העליון.",
            interpretation="הוספת קשת אליפטית עדינה בבסיס תעניק לחפץ יציבות על המשטח.",
            severity="low",
            confidence=0.75,
            region=ImageRegion(x=0.26, y=0.68, width=0.48, height=0.18),
            evidence=["Bottom contour is nearly horizontal compared to top ellipse."],
        ),
    ]
    uncertainties: list[str] = []
    if is_partial:
        uncertainties.append("הציור נמצא בשלב בנייה חלקי — ההערכה מתייחסת רק לקווי הבנייה שכבר שורטטו.")

    base_improve_score = min(0.85, 0.43 + (0.14 * max(0, payload.attempt_number - 1)))
    base_strength_score = min(0.92, 0.66 + (0.10 * max(0, payload.attempt_number - 1)))

    skills = [
        SkillAssessment(
            skill_id=f"{strength_category}.basic",
            score=round(base_strength_score, 2),
            confidence=0.82,
            evidence_finding_ids=["finding-strength-1"],
        ),
        SkillAssessment(
            skill_id=f"{improvement_category}.basic",
            score=round(base_improve_score, 2),
            confidence=0.78,
            evidence_finding_ids=["finding-improve-1", "finding-improve-2"],
        ),
    ]
    return AssessmentOutput(
        detected_subject="basic pencil drawing",
        strengths=strengths,
        improvement_findings=improvements[:3],
        uncertainties=uncertainties,
        skill_assessments=skills,
        primary_strength_id="finding-strength-1",
        primary_improvement_id="finding-improve-1",
        image_quality_status="partial" if is_partial else "ok",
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
