from __future__ import annotations

from drawmentor.contracts import AgentRequest, AgentResponse
from drawmentor.model_provider import ModelProvider
from drawmentor.schemas.assessment import AssessmentOutput, VisualFinding
from drawmentor.schemas.teaching import Exercise, FeedbackPoint, TeachingInput, TeachingOutput


class TeachingAgent:
    name = "TeachingAgent"

    def __init__(self, model_provider: ModelProvider) -> None:
        self.model_provider = model_provider

    async def execute(self, request: AgentRequest[TeachingInput]) -> AgentResponse[TeachingOutput]:
        if getattr(self.model_provider, "is_mock", False):
            output = build_mock_teaching_output(request.payload)
        else:
            output = await self.model_provider.generate_structured_text(
                system_prompt=build_teaching_system_prompt(),
                user_prompt=build_teaching_user_prompt(request.payload),
                output_schema=TeachingOutput,
            )
        warnings = validate_teaching_output(output, request.payload.assessment, request.payload.preferences)
        if warnings and getattr(self.model_provider, "is_mock", False):
            output = build_mock_teaching_output(request.payload)
            warnings = validate_teaching_output(output, request.payload.assessment, request.payload.preferences)
        return AgentResponse(
            agent_name=self.name,
            status="success" if not warnings else "failed",
            payload=output,
            confidence=calculate_teaching_confidence(output, request.payload.assessment),
            warnings=warnings,
            evidence=output.assessment_finding_ids_used,
        )


def build_teaching_system_prompt() -> str:
    return (
        "You are a personal drawing tutor (TeachingAgent). Use only supplied assessment finding IDs, "
        "give clear, simple, non-overwhelming feedback focused on one primary improvement at a time, "
        "explain WHY the correction matters (why_it_matters), ask the student one guided observation "
        "question (observation_question, e.g., 'Is the width of the cup equal to its height?'), "
        "summarize up to 3 improvement points, create one practical exercise, and write the "
        "student-facing feedback in the requested response language. For cube shading, "
        "follow physical light logic strictly: a face oriented toward the light is a light "
        "or mid-light plane, never the darkest form shadow. Cast shadows must travel away "
        "from the light direction. If the light is upper-left-front, do not instruct the "
        "student to make the left/front-facing plane the darkest side; prefer the right, "
        "rear, lower, or turned-away plane depending on the drawn cube orientation."
    )


def build_teaching_user_prompt(payload: TeachingInput) -> str:
    language = "Hebrew" if payload.preferences.response_language == "hebrew" else "English"
    return (
        f"Response language: {language}\n"
        f"Lesson ID: {payload.lesson_id or 'general'}\n"
        f"Attempt number: {payload.attempt_number}\n"
        f"Repeated difficulty skills: {payload.repeated_difficulty_skills}\n"
        f"Teaching preferences: {payload.preferences.model_dump_json()}\n"
        f"Assessment findings: {payload.assessment.model_dump_json()}"
    )


def build_mock_teaching_output(payload: TeachingInput) -> TeachingOutput:
    assessment = payload.assessment
    is_hebrew = payload.preferences.response_language != "english"
    strength_finding = _find_by_id(assessment, assessment.primary_strength_id) or (
        assessment.strengths[0] if assessment.strengths else None
    )
    improvement_finding = _find_by_id(assessment, assessment.primary_improvement_id) or assessment.improvement_findings[0]
    used_ids = [improvement_finding.finding_id]
    strength = None
    if strength_finding:
        strength = FeedbackPoint(
            finding_id=strength_finding.finding_id,
            title="קווי פתיחה ומבנה ברורים" if is_hebrew else "Readable value separation",
            explanation=(
                "ציירת את הצורה המרכזית בקו ברור שמפריד אותה מהדף."
                if is_hebrew
                else "One part of the drawing already reads clearly."
            ),
            practical_action=(
                "שמור על הלחץ העדין הזה גם בשלב קווי הבנייה הבא."
                if is_hebrew
                else "Keep that separation while adjusting the construction lines."
            ),
        )
        used_ids.append(strength_finding.finding_id)

    optional_point = None
    if len(assessment.improvement_findings) > 1 and payload.preferences.max_feedback_points >= 3:
        second = assessment.improvement_findings[1]
        optional_point = FeedbackPoint(
            finding_id=second.finding_id,
            title="עיגוליות הבסיס" if is_hebrew else "Base curvature",
            explanation=second.observation,
            practical_action=(
                "עגל בעדינות את קו הבסיס במקביל לאליפסה העליונה."
                if is_hebrew
                else "Curve the bottom edge parallel to the top ellipse."
            ),
        )
        used_ids.append(second.finding_id)

    target_skill = assessment.skill_assessments[-1].skill_id if assessment.skill_assessments else "line_quality.basic"
    avg_score = (
        sum(s.score for s in assessment.skill_assessments) / len(assessment.skill_assessments)
        if assessment.skill_assessments
        else 0.5
    )

    has_repeated_difficulty = bool(payload.repeated_difficulty_skills) or (payload.attempt_number >= 2 and avg_score < 0.65)
    if avg_score >= 0.65 and payload.attempt_number >= 2:
        next_action = "advance"
    elif has_repeated_difficulty:
        next_action = "alternative_explanation"
    else:
        next_action = "practice_more"

    alt_explanation = None
    if has_repeated_difficulty:
        alt_explanation = (
            "גישה חלופית פשוטה יותר: במקום לצייר את כל החפץ בבת אחת, סמן קודם צלב (+) של ציר אמצע אנכי וקו רוחב אופקי, סמן רק 4 נקודות קצה, ובדוק שהמרחק משמאל ומימין לציר שווה לפני מתיחת הקשתות."
            if is_hebrew
            else "Simpler alternative approach: first draw a center cross (+) with four endpoint dots and verify equal left/right distances before connecting the curves."
        )

    improvement_summaries = [f.observation for f in assessment.improvement_findings[:3]]

    return TeachingOutput(
        strength=strength,
        primary_improvement=FeedbackPoint(
            finding_id=improvement_finding.finding_id,
            title="ייצוב הסימטריה וקווי הבנייה" if is_hebrew else "Stabilize the construction",
            explanation=(
                "הפתח העליון והדפנות מעט צרים או לא סימטריים ביחס לציר המרכזי של הצורה."
                if is_hebrew
                else "The main improvement is to make the structure more consistent."
            ),
            practical_action=(
                "מתח קו אמצע אנכי בהיר מאוד, השווה את המרחק של שתי הדפנות מהציר, והרחב מעט את האליפסה העליונה תוך שמירה על קצוות עגולים."
                if is_hebrew
                else "Lightly mark guide lines before darkening final edges."
            ),
        ),
        optional_additional_point=optional_point,
        exercise=Exercise(
            title="תרגיל ממוקד: ציר אמצע ואליפסה מאוזנת" if is_hebrew else "Ten-minute construction pass",
            duration_minutes=min(payload.preferences.exercise_duration_minutes, 10),
            target_skill_ids=[target_skill],
            steps=(
                [
                    "מתח ציר אנכי בהיר במרכז הדף וסמן עליו את גובה הצורה.",
                    "צייר את האליפסה העליונה ב-2 הקפות קלות מהכתף כך שהחצי העליון והתחתון שווים.",
                    "חבר את הדפנות אל בסיס מעוגל והשווה לניסיון הקודם.",
                ]
                if is_hebrew
                else [
                    "Draw the same simple form three times with very light construction lines.",
                    "Check matching edges before adding darker final lines.",
                    "Circle the version with the clearest structure.",
                ]
            ),
            success_criteria=(
                [
                    "שני צידי הצורה שווים במרחקם מציר האמצע.",
                    "קצוות האליפסה מעוגלים וללא פינות חדות.",
                ]
                if is_hebrew
                else [
                    "Opposing edges use consistent angles.",
                    "The final dark lines follow the light construction.",
                ]
            ),
        ),
        assessment_finding_ids_used=used_ids,
        why_it_matters=(
            "סימטריה סביב ציר מרכזי ואליפסה מאוזנת הם הבסיס שגורם לעין להאמין שהחפץ עומד יציב ובעל נפח תלת-ממדי אמיתי."
            if is_hebrew
            else "Consistent construction around a central axis makes the form read as stable and three-dimensional."
        ),
        observation_question=(
            "התבונן בציור שלך: האם המרחק מהציר המרכזי לדופן השמאלית שווה למרחק לדופן הימנית, והאם רוחב הפתח מתאים לגובה הכללי?"
            if is_hebrew
            else "Look closely at your drawing: is the left side the same distance from the center axis as the right side?"
        ),
        improvement_points_summary=improvement_summaries,
        recommended_next_action=next_action,
        alternative_explanation=alt_explanation,
    )


def validate_teaching_output(
    output: TeachingOutput,
    assessment: AssessmentOutput,
    preferences,
) -> list[str]:
    warnings: list[str] = []
    valid_finding_ids = {
        finding.finding_id for finding in assessment.strengths + assessment.improvement_findings
    }
    used_ids = set(output.assessment_finding_ids_used)
    unknown_ids = used_ids - valid_finding_ids
    if unknown_ids:
        warnings.append(f"Teaching output references unknown finding IDs: {sorted(unknown_ids)}")
    points = [output.primary_improvement]
    if output.strength:
        points.append(output.strength)
    if output.optional_additional_point:
        points.append(output.optional_additional_point)
    if len(points) > preferences.max_feedback_points:
        warnings.append("Teaching output exceeds the maximum feedback points.")
    for point in points:
        if point.finding_id not in valid_finding_ids:
            warnings.append(f"Feedback point references unknown finding ID: {point.finding_id}")
    skill_ids = {skill.skill_id for skill in assessment.skill_assessments}
    missing_skills = set(output.exercise.target_skill_ids) - skill_ids
    if missing_skills and skill_ids:
        warnings.append(f"Exercise targets unknown skill IDs: {sorted(missing_skills)}")
    if output.exercise.duration_minutes > preferences.exercise_duration_minutes:
        warnings.append("Exercise duration exceeds preferences.")
    if not output.exercise.steps:
        warnings.append("Exercise must contain at least one step.")
    if not output.exercise.success_criteria:
        warnings.append("Exercise must contain success criteria.")
    return warnings


def calculate_teaching_confidence(output: TeachingOutput, assessment: AssessmentOutput) -> float:
    valid_ids = {finding.finding_id for finding in assessment.strengths + assessment.improvement_findings}
    if not output.assessment_finding_ids_used:
        return 0.0
    used_valid = [finding_id for finding_id in output.assessment_finding_ids_used if finding_id in valid_ids]
    return round(len(used_valid) / len(output.assessment_finding_ids_used), 2)


def _find_by_id(assessment: AssessmentOutput, finding_id: str | None) -> VisualFinding | None:
    if not finding_id:
        return None
    for finding in assessment.strengths + assessment.improvement_findings:
        if finding.finding_id == finding_id:
            return finding
    return None
