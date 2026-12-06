from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from drawmentor.contracts import AgentRequest, AgentResponse
from drawmentor.image_quality import analyze_image_quality
from drawmentor.model_provider import ModelProvider, OpenAIModelProvider
from drawmentor.schemas.assessment import AssessmentInput, AssessmentOutput, ImageRegion, SkillAssessment, VisualFinding
from drawmentor.skill_graph import (
    ALL_SUPPORTED_CATEGORIES,
    SKILL_GRAPH,
    detect_recurring_difficulty,
    normalize_skill_id,
)

logger = logging.getLogger(__name__)

SUPPORTED_CATEGORIES = set(ALL_SUPPORTED_CATEGORIES)

ASSESSMENT_SYSTEM_PROMPT = """
You are AssessmentAgent, a strict visual drawing analyzer and diagnostic evaluator.
Inspect the drawing image and return only structured JSON matching AssessmentOutput.

Strict non-negotiable rules:
- Analyze visual evidence only from the supplied image. Never fabricate findings you cannot clearly observe.
- Do not write coaching tips, exercises, or lesson plans (TeachingAgent handles pedagogy).
- Use the student's light_source_position as ground truth when evaluating shadows, planes, and cast shadows.
- Always evaluate the drawing strictly in its rotated/upright preview orientation as provided.
- Distinguish clearly between:
  1. Visual observation (what is actually drawn on paper)
  2. Interpretation (which skill principle it reflects)
  3. Recurrence (one_off vs recurring when prior skill history shows repeated low scores)
- Use consistent rubric criteria (0.0-1.0) aligned with the Skill Graph:
  0.00-0.34 = not yet acquired (rubric 0)
  0.35-0.59 = initial control with clear inconsistencies (rubric 1)
  0.60-0.84 = reasonable control with minor fixable errors (rubric 2)
  0.85-1.00 = independent mastery (rubric 3)
- Supported skill_ids include: line_control, observation, basic_shapes, proportion, perspective,
  perspective.one_point, perspective.two_point, perspective.three_point, light_and_shadow,
  composition, textures.
- If the image is blurry, poorly lit, occluded (e.g. hand covering the drawing), heavily angled,
  or too unclear to inspect reliably:
  - Set image_quality_status appropriately ("blurry" | "poor_lighting" | "distorted_angle" | "occluded").
  - Set requires_clarification=true and provide a clear Hebrew retake question in clarification_question.
  - Leave skill_assessments=[], strengths=[], and improvement_findings=[] — NEVER guess scores for unreadable images.
- If the drawing is partial/early-stage, set image_quality_status="partial", note it in uncertainties,
  and assess only what is visibly drawn.
- Include normalized region coordinates (0..1) ONLY for findings whose exact location is visibly clear.
- Never invent confidence > 0.7 when visual evidence is ambiguous; record uncertainties explicitly.
""".strip()


class AssessmentAgent:
    name = "AssessmentAgent"

    def __init__(self, provider: ModelProvider) -> None:
        self.provider = provider

    @property
    def provider_mode(self) -> Literal["openai", "mock"]:
        return "mock" if getattr(self.provider, "is_mock", False) else "openai"

    async def execute(self, request: AgentRequest[AssessmentInput]) -> AgentResponse[AssessmentOutput]:
        payload = request.payload
        requested_categories = [c for c in payload.requested_categories if c in SUPPORTED_CATEGORIES]
        if not requested_categories:
            requested_categories = ["line_control", "proportion", "light_and_shadow"]

        # 1. Deterministic image quality pre-check (never score unreadable/blurry/dark/occluded images)
        raw_bytes: bytes | None = None
        if payload.image_local_path:
            img_path = Path(payload.image_local_path)
            if img_path.exists() and img_path.is_file():
                try:
                    raw_bytes = img_path.read_bytes()
                except OSError:
                    raw_bytes = None

        quality = analyze_image_quality(raw_bytes, image_quality_hint=payload.image_quality_hint)
        quality_metrics = {
            "width": quality.width,
            "height": quality.height,
            "mean_brightness": quality.mean_brightness,
            "contrast_std": quality.contrast_std,
            "edge_energy": quality.edge_energy,
            "center_dark_ratio": quality.center_dark_ratio,
            "metrics_source": quality.metrics_source,
        }

        if not quality.is_readable:
            output = AssessmentOutput(
                detected_subject=None,
                strengths=[],
                improvement_findings=[],
                uncertainties=[quality.issue_he or "איכות הצילום אינה מאפשרת אבחון חזותי אמין."],
                skill_assessments=[],
                primary_strength_id=None,
                primary_improvement_id=None,
                requires_clarification=True,
                clarification_question=quality.issue_he or "איכות הצילום אינה מספיקה. אנא צלם שוב בתאורה ברורה ומלמעלה.",
                image_quality_status=quality.status,
                image_quality_issue=quality.issue_he,
                image_quality_metrics=quality_metrics,
                diagnosis_mode=payload.diagnosis_mode,
                model_provider_mode=self.provider_mode,
                is_mock=self.provider_mode == "mock",
            )
            return AgentResponse(
                agent_name=self.name,
                status="clarification_required",
                payload=output,
                confidence=0.1,
                warnings=[f"image_quality_{quality.status}"],
                evidence=[],
            )

        # 2. Run real or mock provider
        if self.provider.is_mock:
            output = _build_mock_assessment_output(
                payload,
                requested_categories,
                quality_status=quality.status,
                quality_metrics=quality_metrics,
            )
            output.model_provider_mode = "mock"
            output.is_mock = True
        else:
            output = await self.provider.analyze_image(
                system_prompt=ASSESSMENT_SYSTEM_PROMPT,
                user_prompt=_build_user_prompt(payload, requested_categories),
                image_url=payload.drawing.storage_url,
                output_schema=AssessmentOutput,
            )
            output.model_provider_mode = "openai"
            output.is_mock = False
            output.diagnosis_mode = payload.diagnosis_mode
            output.image_quality_metrics = quality_metrics
            if quality.status == "partial" and output.image_quality_status == "ok":
                output.image_quality_status = "partial"
                if not any("חלקי" in u or "partial" in u.lower() for u in output.uncertainties):
                    output.uncertainties.append("הציור נראה חלקי או בשלב התחלתי — האבחון מתייחס לחלק שצויר בלבד.")

        # 3. Enforce invariant: unreadable images NEVER receive skill scores or fabricated findings
        if output.image_quality_status in ("blurry", "poor_lighting", "distorted_angle", "occluded"):
            output.requires_clarification = True
            output.skill_assessments = []
            output.strengths = []
            output.improvement_findings = []
            output.primary_strength_id = None
            output.primary_improvement_id = None
            if not output.clarification_question:
                output.clarification_question = (
                    output.image_quality_issue
                    or "איכות הצילום אינה מאפשרת בדיקה אמינה. אנא צלם שוב בתאורה ברורה ומלמעלה."
                )

        # 4. Annotate recurrence on findings based on student's prior history
        _annotate_recurrence(output, payload)

        warnings: list[str] = []
        if output.is_mock:
            warnings.append("mock_provider_active")

        if output.requires_clarification:
            return AgentResponse(
                agent_name=self.name,
                status="clarification_required",
                payload=output,
                confidence=_average_confidence(output),
                warnings=warnings,
                evidence=_collect_evidence(output),
            )

        if not output.improvement_findings:
            warnings.append("No improvement findings returned by AssessmentAgent.")

        return AgentResponse(
            agent_name=self.name,
            status="success",
            payload=output,
            confidence=_average_confidence(output),
            warnings=warnings,
            evidence=_collect_evidence(output),
        )


def _annotate_recurrence(output: AssessmentOutput, payload: AssessmentInput) -> None:
    history = payload.student.previous_skill_history
    prev_scores = payload.student.previous_skill_scores
    for finding in output.improvement_findings:
        if finding.recurrence_type != "unknown":
            continue
        canon = normalize_skill_id(finding.category)
        scores = list(history.get(canon, []))
        # Also include alias keys in history
        for k, vals in history.items():
            if k != canon and normalize_skill_id(k) == canon:
                scores.extend(vals)
        if not scores:
            for k, val in prev_scores.items():
                if normalize_skill_id(k) == canon:
                    scores.append(val)
        is_rec, rec_status = detect_recurring_difficulty(scores)
        if is_rec:
            finding.recurrence_type = "recurring"
        elif scores:
            finding.recurrence_type = "one_off"
        else:
            finding.recurrence_type = "one_off" if finding.severity in ("low", "medium", "high") else "unknown"


def build_assessment_system_prompt() -> str:
    return ASSESSMENT_SYSTEM_PROMPT


def build_assessment_user_prompt(
    payload: AssessmentInput,
    requested_categories: list[str] | None = None,
) -> str:
    cats = requested_categories or payload.requested_categories
    task_desc = payload.task_description
    if payload.step_goal:
        task_desc = f"{task_desc} | Current step goal: {payload.step_goal}"
    prior_block = (
        f"\nPrevious snapshot findings to compare against (check if improved or worsening): "
        f"{' | '.join(payload.previous_findings_summary)}"
        if payload.previous_findings_summary
        else ""
    )
    return (
        f"Diagnosis mode: {payload.diagnosis_mode}\n"
        f"Task: {task_desc}\n"
        f"Student intent: {payload.student_intent or 'not provided'}\n"
        f"Intended light source: {payload.light_source_position or 'not specified'}\n"
        f"Medium: {payload.medium}\n"
        f"Lesson ID: {payload.lesson_id or 'free_practice'}\n"
        f"Attempt number: {payload.attempt_number}\n"
        f"Requested categories: {', '.join(cats)}\n"
        f"Student experience level: {payload.student.experience_level}\n"
        f"Previous skill scores: {payload.student.previous_skill_scores}\n"
        f"Image quality hint: {payload.image_quality_hint or 'none'}"
        f"{prior_block}"
    )


_build_user_prompt = build_assessment_user_prompt


def _build_mock_assessment_output(
    payload: AssessmentInput,
    requested_categories: list[str],
    *,
    quality_status: str = "ok",
    quality_metrics: dict | None = None,
) -> AssessmentOutput:
    """Deterministic mock assessment strictly for offline tests & explicit mock mode."""
    is_partial = quality_status == "partial" or "חלקי" in payload.task_description or "partial" in payload.task_description.lower()
    missing_context = (
        not payload.task_description.strip()
        or (
            not payload.student_intent
            and not is_partial
            and not payload.lesson_id
            and payload.diagnosis_mode != "step_check"
        )
    )
    if missing_context:
        return AssessmentOutput(
            detected_subject="unclear pencil sketch",
            uncertainties=["Student intent was not provided, so alignment with goal cannot be verified."],
            requires_clarification=True,
            clarification_question="מה ניסית לתרגל בציור הזה? (למשל: פרופורציה, קווים ישרים, פרספקטיבה או אור וצל)",
            image_quality_status="ok",
            image_quality_metrics=quality_metrics,
            diagnosis_mode=payload.diagnosis_mode,
            model_provider_mode="mock",
            is_mock=True,
        )
    primary_category = requested_categories[0]
    canonical_primary = normalize_skill_id(primary_category)
    secondary_category = requested_categories[1] if len(requested_categories) > 1 else canonical_primary
    canonical_secondary = normalize_skill_id(secondary_category)

    # Check if student has repeated low scores on this skill to preserve deterministic scoring consistency
    prev_hist = list(payload.student.previous_skill_history.get(canonical_primary, []))
    for k, vals in payload.student.previous_skill_history.items():
        if k != canonical_primary and normalize_skill_id(k) == canonical_primary:
            prev_hist.extend(vals)
    is_recurring, _ = detect_recurring_difficulty(prev_hist)

    strength_finding = VisualFinding(
        finding_id="finding-strength-1",
        category=secondary_category,
        observation="קווי הבנייה הבסיסיים והמיקום הכללי בדף ברורים וניתנים לקריאה.",
        interpretation="יש בסיס טוב להמשך דיוק בשלב הבא.",
        severity="info",
        confidence=0.80,
        region=ImageRegion(x=0.18, y=0.22, width=0.55, height=0.52),
        evidence=["הצורה המרכזית ממוקמת בבירור בתוך שטח הדף.", "ניתן להבחין בכוונת המבנה הכולל."],
        recurrence_type="unknown",
    )

    improvement_copy = {
        "proportion": (
            "יחס הגובה-רוחב של הצורה המרכזית סוטה לעומת קווי הייחוס.",
            "נדרשת בדיקת יחסי גובה ורוחב לפני סגירת קווי המתאר.",
            ImageRegion(x=0.24, y=0.20, width=0.52, height=0.58),
            ["הרוחב בחלק העליון אינו תואם ליחס הבסיס.", "חסרים סימני מדידה בקווי בנייה בהירים."],
        ),
        "perspective": (
            "קווי העומק בצד המרוחק מתבדרים במקום להתכנס לנקודת מגוז עקבית על קו האופק.",
            "התכנסות העומק אינה עקבית ופוגעת בתחושת התלת-ממד.",
            ImageRegion(x=0.36, y=0.24, width=0.44, height=0.46),
            ["שני קווי עומק מקבילים מתרחקים זה מזה במקום להתקרב אל קו האופק."],
        ),
        "perspective.one_point": (
            "קווי העומק אינם מתכנסים כולם אל אותה נקודת מגוז על קו האופק.",
            "יש ליישר את כל קווי העומק אל נקודת מגוז יחידה.",
            ImageRegion(x=0.35, y=0.25, width=0.45, height=0.45),
            ["קו עומק עליון ותחתון מצביעים לגבהים שונים על קו האופק."],
        ),
        "perspective.two_point": (
            "הקווים האנכיים נוטים הצידה ושתי נקודות המגוז אינן יושבות על אותו קו אופק.",
            "בפרספקטיבה של שתי נקודות מגוז יש לשמור על אנכים ישרים ואופק אחיד.",
            ImageRegion(x=0.28, y=0.24, width=0.48, height=0.48),
            ["הקצה הימני והשמאלי מתכנסים לגבהים שונים."],
        ),
        "perspective.three_point": (
            "הקווים האנכיים אינם מתכנסים בעקביות אל נקודת המגוז השלישית.",
            "חסרה התכנסות מבוקרת בציר הגובה למבט-על/מבט-תחתית.",
            ImageRegion(x=0.30, y=0.18, width=0.42, height=0.60),
            ["הצלעות האנכיות מקבילות במקום להתכנס אל נקודת המגוז השלישית."],
        ),
        "light_and_shadow": (
            "המעבר בין המישור המואר למישור המוצל והצל המוטל אינו עקבי עם מקור האור.",
            "נדרשת הפרדה ברורה יותר בין אזור אור, צל עצמי וצל מוטל ממקור אור יחיד.",
            ImageRegion(x=0.42, y=0.35, width=0.40, height=0.42),
            ["מישורים בכיוונים מנוגדים קיבלו דרגת כהות דומה.", "כיוון הצל המוטל אינו מופנה הרחק ממקור האור."],
        ),
        "line_control": (
            "חלק מקווי המתאר מורכבים ממקטעים קצרים ('קווים פרוותיים') בלחץ לא אחיד.",
            "נדרשת מתיחת קו רציפה יותר מהכתף והבחנה בין קו בנייה בהיר לקו סופי.",
            ImageRegion(x=0.20, y=0.28, width=0.58, height=0.44),
            ["נראים חיבורים קצרים וחופפים לאורך הקו הארוך."],
        ),
        "basic_shapes": (
            "האליפסות או הפאות של הגוף הבסיסי נראות שטוחות וחסרות ציר סימטריה אחיד.",
            "נדרש חיזוק של בניית הנפח סביב ציר מרכזי ברור.",
            ImageRegion(x=0.25, y=0.25, width=0.50, height=0.50),
            ["הבסיס התחתון שטוח ביחס לקשת העליונה."],
        ),
        "composition": (
            "הנושא המרכזי צמוד מדי לשולי הדף וחסר איזון בחלל השלילי.",
            "מיקום מאוזן יותר יחזק את מוקד העניין.",
            ImageRegion(x=0.12, y=0.15, width=0.72, height=0.68),
            ["שוליים צפופים בצד אחד לעומת שטח ריק גדול בצד הנגדי."],
        ),
        "observation": (
            "הזוויות החיצוניות צוירו כסימטריות מדי במקום לפי התצפית הישירה.",
            "השוואת זוויות וחלל שלילי תשפר את הדיוק.",
            ImageRegion(x=0.22, y=0.22, width=0.54, height=0.52),
            ["קווי השיפוע ישרים מדי ביחס למבנה החפץ."],
        ),
        "textures": (
            "המרקם מפוזר באחידות על כל המשטח ומטשטש את מבנה האור והצל.",
            "יש למקד מרקם בעיקר באזור המעבר (חצי-טון) ולהשאיר את הצל והאור קריאים.",
            ImageRegion(x=0.30, y=0.30, width=0.44, height=0.44),
            ["צפיפות קווי המרקם זהה באזור המואר ובאזור המוצל."],
        ),
    }

    obs_text, interp_text, region, ev_list = improvement_copy.get(
        canonical_primary,
        (
            f"ניכרת חוסר עקביות בקטגוריה {primary_category} בחלק המרכזי של הציור.",
            "דיוק שלב הבנייה הראשוני ישפר את הבהירות והמבנה.",
            ImageRegion(x=0.28, y=0.28, width=0.44, height=0.44),
            [f"זוהה אזור הדורש חיזוק במיומנות {primary_category}."],
        ),
    )

    improvement_finding = VisualFinding(
        finding_id="finding-improve-1",
        category=primary_category,
        observation=obs_text,
        interpretation=interp_text,
        severity="high" if is_recurring else "medium",
        confidence=0.78,
        region=region,
        evidence=ev_list,
        recurrence_type="recurring" if is_recurring else "one_off",
    )

    # Consistent deterministic scoring:
    # - recurring difficulty keeps score in struggle band (~0.45) unless attempt >= 3 without low history
    # - advanced/intermediate students start higher unless history shows struggle
    if is_recurring:
        primary_score = 0.46
    elif payload.student.experience_level == "advanced":
        primary_score = 0.78 if payload.attempt_number >= 2 else 0.68
    elif payload.student.experience_level == "intermediate":
        primary_score = 0.74 if payload.attempt_number >= 2 else 0.62
    else:
        primary_score = 0.72 if payload.attempt_number >= 2 else 0.56

    secondary_score = 0.78 if payload.student.experience_level in ("intermediate", "advanced") else 0.70

    # Store both canonical skill_id (and keep clean SkillAssessment structure)
    primary_skill_id = canonical_primary if canonical_primary in SKILL_GRAPH else f"{primary_category}.basic"
    secondary_skill_id = canonical_secondary if canonical_secondary in SKILL_GRAPH else f"{secondary_category}.basic"

    skill_assessments = [
        SkillAssessment(
            skill_id=primary_skill_id,
            score=primary_score,
            confidence=0.78,
            evidence_finding_ids=[improvement_finding.finding_id],
        )
    ]
    if secondary_skill_id != primary_skill_id:
        skill_assessments.append(
            SkillAssessment(
                skill_id=secondary_skill_id,
                score=secondary_score,
                confidence=0.76,
                evidence_finding_ids=[strength_finding.finding_id],
            )
        )

    uncertainties = [
        "מצב Mock פעיל — אבחון זה הוא סימולציה דטרמיניסטית לבדיקות ואינו ניתוח ראייה אמיתי של הציור."
    ]
    if is_partial:
        uncertainties.append("הציור נראה חלקי או בשלב התחלתי — ההערכה מתייחסת רק למה שכבר צויר בדף.")

    return AssessmentOutput(
        detected_subject=f"{payload.medium} drawing ({payload.task_description[:48]})",
        strengths=[strength_finding],
        improvement_findings=[improvement_finding],
        uncertainties=uncertainties,
        skill_assessments=skill_assessments,
        primary_strength_id=strength_finding.finding_id,
        primary_improvement_id=improvement_finding.finding_id,
        requires_clarification=False,
        clarification_question=None,
        image_quality_status="partial" if is_partial else "ok",
        image_quality_issue="הציור נראה חלקי או בשלב התחלתי." if is_partial else None,
        image_quality_metrics=quality_metrics,
        diagnosis_mode=payload.diagnosis_mode,
        model_provider_mode="mock",
        is_mock=True,
    )


def _average_confidence(output: AssessmentOutput) -> float:
    confidences = [
        *[item.confidence for item in output.strengths],
        *[item.confidence for item in output.improvement_findings],
        *[item.confidence for item in output.skill_assessments],
    ]
    if not confidences:
        return 0.3
    return round(sum(confidences) / len(confidences), 3)


def _collect_evidence(output: AssessmentOutput) -> list[str]:
    evidence: list[str] = []
    for finding in [*output.strengths, *output.improvement_findings]:
        evidence.extend(finding.evidence)
    return evidence
