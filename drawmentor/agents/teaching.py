from __future__ import annotations

import logging
from typing import Literal

from drawmentor.contracts import AgentRequest, AgentResponse
from drawmentor.curriculum import get_lesson
from drawmentor.model_provider import ModelProvider
from drawmentor.schemas.assessment import AssessmentOutput, VisualFinding
from drawmentor.schemas.teaching import Exercise, FeedbackPoint, TeachingInput, TeachingOutput
from drawmentor.skill_graph import normalize_skill_id
from drawmentor.svg_demos import build_skill_demonstration

logger = logging.getLogger(__name__)

TEACHING_SYSTEM_PROMPT = """
You are TeachingAgent, a personal drawing tutor.
You receive ONLY structured AssessmentOutput, TeachingPreferences, and an auditable pedagogical DecisionContext.
You NEVER receive the raw drawing image.

Strict pedagogical rules:
- Use ONLY finding IDs that exist in AssessmentOutput. Never invent visual facts or unseen defects.
- Limit corrections to AT MOST 1-2 points (1 primary_improvement, and optional_additional_point only if max_feedback_points >= 2 and a second distinct finding exists).
- Explain BOTH HOW to fix and WHY it matters.
- Include graduated_steps (step-by-step instructions), socratic_questions (guiding observation questions),
  hints_before_solution (1-2 progressive hints before giving the full fix), and understanding_check_question.
- Adapt explanation depth to student_level:
  - beginner: plain concrete language, short steps, simple analogies.
  - intermediate: precise structural terms (horizon, planes, negative space, value grouping).
  - advanced: subtle geometric/optical calibration, value hierarchy, deliberate design trade-offs.
- Honor decision_context.recommended_action when supplied (especially alternative_explanation / breakdown for recurring difficulty).
- Light & shadow physics guardrail: Cast shadows must travel away from the light direction (for example, upper-left-front light illuminates the top/left/front planes and casts shadows down and to the right).
- Write in preferences.response_language (default Hebrew).
- Return ONLY JSON matching TeachingOutput.
""".strip()


def build_teaching_system_prompt() -> str:
    return TEACHING_SYSTEM_PROMPT


class TeachingAgent:
    name = "TeachingAgent"

    def __init__(self, provider: ModelProvider) -> None:
        self.provider = provider

    @property
    def provider_mode(self) -> Literal["openai", "mock"]:
        return "mock" if getattr(self.provider, "is_mock", False) else "openai"

    async def execute(self, request: AgentRequest[TeachingInput]) -> AgentResponse[TeachingOutput]:
        payload = request.payload
        if payload.assessment.requires_clarification:
            return AgentResponse(
                agent_name=self.name,
                status="clarification_required",
                payload=None,
                confidence=0.2,
                warnings=["Assessment requires clarification before teaching."],
                evidence=[],
            )

        if self.provider.is_mock:
            output = _build_mock_teaching_output(payload)
        else:
            output = await self.provider.generate_structured_text(
                system_prompt=TEACHING_SYSTEM_PROMPT,
                user_prompt=_build_user_prompt(payload),
                output_schema=TeachingOutput,
            )
            # Enforce max 2 corrections & attach deterministic decision/SVG metadata
            if payload.preferences.max_feedback_points < 2:
                output.optional_additional_point = None
            _enrich_teaching_output(output, payload)

        warnings = validate_teaching_against_assessment(output, payload.assessment)
        if warnings:
            return AgentResponse(
                agent_name=self.name,
                status="validation_failed",
                payload=None,
                confidence=0.0,
                warnings=warnings,
                evidence=[],
            )

        if self.provider.is_mock:
            warnings.append("mock_provider_active")

        return AgentResponse(
            agent_name=self.name,
            status="success",
            payload=output,
            confidence=0.85,
            warnings=warnings,
            evidence=output.assessment_finding_ids_used,
        )


def validate_teaching_against_assessment(
    output: TeachingOutput,
    assessment: AssessmentOutput,
    preferences: object | None = None,
) -> list[str]:
    warnings: list[str] = []
    valid_ids = {
        *[finding.finding_id for finding in assessment.strengths],
        *[finding.finding_id for finding in assessment.improvement_findings],
    }
    valid_skills = {skill.skill_id for skill in assessment.skill_assessments}
    valid_canon_skills = {normalize_skill_id(s) for s in valid_skills}

    referenced = [output.primary_improvement.finding_id, *output.assessment_finding_ids_used]
    if output.strength:
        referenced.append(output.strength.finding_id)
    if output.optional_additional_point:
        referenced.append(output.optional_additional_point.finding_id)

    unknown_findings = sorted({fid for fid in referenced if fid not in valid_ids})
    if unknown_findings:
        warnings.append(f"TeachingOutput referenced unknown finding IDs: {', '.join(unknown_findings)}")

    return warnings


validate_teaching_output = validate_teaching_against_assessment


def _build_user_prompt(payload: TeachingInput) -> str:
    return (
        f"Teaching preferences: {payload.preferences.model_dump_json()}\n"
        f"Lesson ID: {payload.lesson_id or 'free_practice'}\n"
        f"Attempt number: {payload.attempt_number}\n"
        f"Repeated difficulty skills: {payload.repeated_difficulty_skills}\n"
        f"DecisionEngine context: {payload.decision_context or {}}\n"
        f"Assessment output JSON: {payload.assessment.model_dump_json()}"
    )


def _enrich_teaching_output(output: TeachingOutput, payload: TeachingInput) -> None:
    decision = payload.decision_context or {}
    if decision:
        output.decision_rule_id = decision.get("rule_id")
        output.decision_rationale = decision.get("rationale_he", output.decision_rationale)
        action = decision.get("action")
        if action in ("advance", "practice_more", "alternative_explanation", "breakdown_task", "diagnostic_check"):
            output.recommended_next_action = action  # type: ignore[assignment]
        if not output.graduated_steps and decision.get("breakdown_steps"):
            output.graduated_steps = list(decision["breakdown_steps"])

    primary_skill = decision.get("target_skill_id") or (
        payload.assessment.improvement_findings[0].category
        if payload.assessment.improvement_findings
        else "line_control"
    )
    if not output.svg_demonstration:
        output.svg_demonstration = build_skill_demonstration(
            primary_skill,
            findings=payload.assessment.improvement_findings,
        )
    if not output.socratic_questions and output.observation_question:
        output.socratic_questions = [output.observation_question]
    if not output.hints_before_solution:
        output.hints_before_solution = [
            "רמז 1: עצור לרגע והשווה רק את קווי הבנייה הבהירים לפני שתעבור לפרטים.",
            "רמז 2: בדוק בהדגמה הגאומטרית את קווי העזר (אופק / ציר / כיוון אור) מול הציור שלך.",
        ]
    if not output.understanding_check_question:
        output.understanding_check_question = "במשפט אחד — מה הדבר הראשון שתשנה בניסיון המתוקן שלך?"


def _build_mock_teaching_output(payload: TeachingInput) -> TeachingOutput:
    assessment = payload.assessment
    primary_finding = _find_by_id(assessment.improvement_findings, assessment.primary_improvement_id)
    if primary_finding is None and assessment.improvement_findings:
        primary_finding = assessment.improvement_findings[0]
    if primary_finding is None:
        raise ValueError("Cannot build teaching output without an improvement finding.")

    strength_finding = _find_by_id(assessment.strengths, assessment.primary_strength_id)
    if strength_finding is None and assessment.strengths:
        strength_finding = assessment.strengths[0]

    is_english = payload.preferences.response_language == "english"
    level = payload.preferences.student_level
    decision = payload.decision_context or {}
    primary_skill_canon = normalize_skill_id(
        decision.get("target_skill_id") or primary_finding.category
    )
    target_skills = [skill.skill_id for skill in assessment.skill_assessments[:2]] or [primary_skill_canon]

    # Respect DecisionEngine first, with deterministic fallback if called directly without decision_context
    has_repeated_difficulty = bool(payload.repeated_difficulty_skills) or primary_finding.recurrence_type == "recurring"
    if decision and decision.get("action") in (
        "advance",
        "practice_more",
        "alternative_explanation",
        "breakdown_task",
        "diagnostic_check",
    ):
        recommended_action = decision["action"]
    elif has_repeated_difficulty:
        recommended_action = "alternative_explanation"
    else:
        avg_score = (
            sum(s.score for s in assessment.skill_assessments) / len(assessment.skill_assessments)
            if assessment.skill_assessments
            else 0.5
        )
        recommended_action = "advance" if (avg_score >= 0.72 and payload.attempt_number >= 2) else "practice_more"

    # Level-adaptive explanation depth
    if is_english:
        level_note = {
            "beginner": "Keep it simple: focus on one light guide line first.",
            "intermediate": "Check structural alignment and value grouping before refining edges.",
            "advanced": "Calibrate subtle geometric ratios and edge hierarchy intentionally.",
        }.get(level, "Focus on one concrete visual check.")
        strength_point = (
            FeedbackPoint(
                finding_id=strength_finding.finding_id,
                title=f"Solid {strength_finding.category.replace('_', ' ')}",
                explanation=strength_finding.observation,
                practical_action="Keep this clear structural foundation in your next attempt.",
            )
            if strength_finding
            else None
        )
        improvement_point = FeedbackPoint(
            finding_id=primary_finding.finding_id,
            title=f"Refine {primary_finding.category.replace('_', ' ')}",
            explanation=f"{primary_finding.observation} {level_note}",
            practical_action="Sketch light construction guides first and verify angles before darkening.",
        )
        why_it_matters = "Clear underlying geometry and value separation create believable 3D form."
        observation_question = "Before redrawing, which single edge or plane drifts furthest from your guide line?"
        socratic_questions = [
            observation_question,
            "If you trace a straight guide across the page, where does your drawing diverge from it?",
        ]
        hints_before_solution = [
            "Hint 1: Squint at your drawing for 3 seconds and compare only the largest shape ratios.",
            "Hint 2: Place two tiny reference dots before committing to the final line.",
        ]
        understanding_check = "In one sentence, what exact visual check will you perform before drawing the final line?"
        graduated_steps = list(decision.get("breakdown_steps") or [
            "Step 1: Draw light construction guides (horizon/axis/bounding box).",
            "Step 2: Verify the single main correction against the geometric demo.",
            "Step 3: Reinforce only the verified final contour.",
        ])
        alt_explanation = (
            "Let's simplify the task into 3 tiny checkpoints instead of drawing the whole object at once."
            if recommended_action == "alternative_explanation"
            else None
        )
        ex_title = decision.get("recommended_exercise_title") or f"Focused {primary_skill_canon} drill"
        exercise = Exercise(
            title=ex_title,
            duration_minutes=min(payload.preferences.exercise_duration_minutes, 15),
            target_skill_ids=target_skills,
            steps=graduated_steps,
            success_criteria=[
                "Light guide lines are visible before final strokes.",
                "The single priority correction visibly improves compared to the prior attempt.",
            ],
        )
    else:
        level_note = {
            "beginner": "נשמור על זה פשוט וברור: מתמקדים כרגע בבדיקה אחת קלה לפני פרטים.",
            "intermediate": "ברמת הביניים כדאי לאמת צירים, זוויות וחלוקת מישורים לפני ההדגשה הסופית.",
            "advanced": "ברמה מתקדמת בדוק דיוק עדין של זוויות קיצור, היררכיית ערכים ושליטה בקצוות.",
        }.get(level, "נתמקד כעת בצעד מעשי אחד מדיד.")
        strength_point = (
            FeedbackPoint(
                finding_id=strength_finding.finding_id,
                title=f"נקודת חוזק ב-{strength_finding.category}",
                explanation=strength_finding.observation,
                practical_action="שמור על הבסיס הטוב הזה גם בניסיון המתוקן.",
            )
            if strength_finding
            else None
        )
        improvement_point = FeedbackPoint(
            finding_id=primary_finding.finding_id,
            title=f"מיקוד לשיפור ב-{primary_finding.category}",
            explanation=f"{primary_finding.observation} {level_note}",
            practical_action="בנה תחילה קווי עזר בהירים ובדוק זוויות/יחסים לפני חיזוק הקו הסופי.",
        )
        why_it_matters = "בדיקת שלד הבנייה, קווי העומק או כיוון האור בשלב מוקדם מונעת עיוותים ומעניקה לציור תחושת נפח אמינה."
        observation_question = "התבונן רגע בציור שלך מול הדגמת התיקון: איזה קו או מישור אחד סוטה הכי הרבה מקו העזר?"
        socratic_questions = [
            observation_question,
            "אם תניח עיפרון ישר מעל קו העומק או הציר שלך, לאן הקו באמת מכוון?",
        ]
        hints_before_solution = [
            "רמז 1: השווה קודם רק את המסגרת החיצונית או את כיוון האור, והתעלם מפרטים קטנים.",
            "רמז 2: סמן שתי נקודות עזר בהירות בדף לפני שאתה מותח את הקו הסופי.",
        ]
        understanding_check = "לפני שמתחילים לתקן — מה בדיוק תבדוק ראשון על הדף בניסיון הבא?"
        graduated_steps = list(
            decision.get("breakdown_steps")
            or [
                "שלב 1: שרטט קווי עזר בהירים בלבד (ציר / קו אופק / חץ אור).",
                "שלב 2: בצע רק את התיקון המרכזי האחד שזוהה בהדגמה הגאומטרית.",
                "שלב 3: השווה מול הניסיון הקודם והדגש קו סופי נקי.",
            ]
        )
        lesson = get_lesson(payload.lesson_id) if payload.lesson_id else None
        alt_explanation = None
        if recommended_action == "alternative_explanation":
            alt_explanation = (
                lesson.get("alternative_explanation")
                if lesson and lesson.get("alternative_explanation")
                else "בגלל שהקושי חוזר, נעצור ונפרק את התרגיל לצעדים זעירים: קודם שלד בנייה בהיר ב-3 קווים בלבד, ורק אחרי אישור נמשיך."
            )
        ex_title = decision.get("recommended_exercise_title") or f"תרגול ממוקד: {primary_finding.category}"
        exercise = Exercise(
            title=ex_title,
            duration_minutes=min(payload.preferences.exercise_duration_minutes, 15),
            target_skill_ids=target_skills,
            steps=graduated_steps,
            success_criteria=[
                "קיימת הבחנה ברורה בין קווי בנייה בהירים לקו סופי.",
                "ניכר שיפור ממוקד בנקודה המרכזית לעומת הניסיון הקודם.",
            ],
        )

    # Cap at 1-2 improvement points strictly
    optional_point: FeedbackPoint | None = None
    if payload.preferences.max_feedback_points >= 2 and len(assessment.improvement_findings) > 1:
        second = next(
            (f for f in assessment.improvement_findings if f.finding_id != primary_finding.finding_id),
            None,
        )
        if second is not None:
            optional_point = FeedbackPoint(
                finding_id=second.finding_id,
                title=f"נקודה משנית ב-{second.category}" if not is_english else f"Secondary check: {second.category}",
                explanation=second.observation,
                practical_action="בדוק זאת רק לאחר סיום התיקון המרכזי." if not is_english else "Check this only after fixing the main point.",
            )

    used_ids = [primary_finding.finding_id]
    if strength_finding:
        used_ids.append(strength_finding.finding_id)
    if optional_point:
        used_ids.append(optional_point.finding_id)

    summary_points = [f.observation for f in assessment.improvement_findings[:2]]
    svg_demo = build_skill_demonstration(primary_skill_canon, findings=assessment.improvement_findings)

    return TeachingOutput(
        strength=strength_point,
        primary_improvement=improvement_point,
        optional_additional_point=optional_point,
        exercise=exercise,
        assessment_finding_ids_used=used_ids,
        why_it_matters=why_it_matters,
        observation_question=observation_question,
        improvement_points_summary=summary_points,
        recommended_next_action=recommended_action,  # type: ignore[arg-type]
        alternative_explanation=alt_explanation,
        graduated_steps=graduated_steps,
        socratic_questions=socratic_questions,
        hints_before_solution=hints_before_solution,
        understanding_check_question=understanding_check,
        decision_rationale=decision.get("rationale_he", ""),
        decision_rule_id=decision.get("rule_id"),
        svg_demonstration=svg_demo,
    )


def _find_by_id(findings: list[VisualFinding], finding_id: str | None) -> VisualFinding | None:
    if not finding_id:
        return None
    for finding in findings:
        if finding.finding_id == finding_id:
            return finding
    return None
