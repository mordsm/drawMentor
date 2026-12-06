from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from drawmentor.schemas.assessment import AssessmentOutput
from drawmentor.skill_graph import (
    detect_recurring_difficulty,
    evaluate_skill_mastery,
    get_skill,
    normalize_skill_id,
)

DecisionAction = Literal[
    "advance",
    "practice_more",
    "alternative_explanation",
    "breakdown_task",
    "diagnostic_check",
    "retake_photo",
]


@dataclass
class PedagogicalDecision:
    rule_id: str
    action: DecisionAction
    target_skill_id: str
    recommended_exercise_id: str
    recommended_exercise_title: str
    rationale_he: str
    evidence_summary: list[str] = field(default_factory=list)
    confidence: float = 0.75
    breakdown_steps: list[str] = field(default_factory=list)
    should_advance_stage: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "action": self.action,
            "target_skill_id": self.target_skill_id,
            "recommended_exercise_id": self.recommended_exercise_id,
            "recommended_exercise_title": self.recommended_exercise_title,
            "rationale_he": self.rationale_he,
            "evidence_summary": list(self.evidence_summary),
            "confidence": self.confidence,
            "breakdown_steps": list(self.breakdown_steps),
            "should_advance_stage": self.should_advance_stage,
        }


SKILL_TO_EXERCISE: dict[str, tuple[str, str, str]] = {
    "proportion": (
        "proportion_ratio_grid",
        "תרגיל מדידת יחסי גובה-רוחב וצירים",
        "זוהה קושי בפרופורציות, ולכן נבחר תרגיל ממוקד למדידת יחסים בין רוחב לגובה לפני סגירת קווי מתאר.",
    ),
    "perspective": (
        "perspective_vp_1pt",
        "תרגיל התכנסות לנקודת מגוז על קו אופק",
        "זוהה קושי בפרספקטיבה, ולכן נבחר תרגיל ממוקד לבניית קו אופק ונקודת מגוז ברורה.",
    ),
    "perspective.one_point": (
        "perspective_vp_1pt",
        "תרגיל נקודת מגוז אחת ויישור קווי עומק",
        "זוהה חוסר התכנסות בפרספקטיבה של נקודת מגוז אחת, ולכן נבחר תרגיל התכנסות לנקודה יחידה.",
    ),
    "perspective.two_point": (
        "perspective_vp_2pt",
        "תרגיל שתי נקודות מגוז ושמירה על אנכים",
        "זוהה קושי בפרספקטיבה בשתי נקודות מגוז, ולכן נבחר תרגיל ייעודי עם שתי נקודות על אופק אחד.",
    ),
    "perspective.three_point": (
        "perspective_vp_3pt",
        "תרגיל שלוש נקודות מגוז למבט על/תחתית",
        "זוהה קושי בהתכנסות האנכים ב-3 נקודות מגוז, ולכן נבחר תרגיל התכנסות לנקודה שלישית.",
    ),
    "light_and_shadow": (
        "single_light_source_planes",
        "תרגיל מקור אור יחיד — 3 ערכי טון וצל מוטל",
        "זוהתה אי-עקביות בהצללה ביחס למקור האור, ולכן נבחר תרגיל ממוקד במקור אור יחיד והפרדת מישורים.",
    ),
    "line_control": (
        "line_ghosting_control",
        "תרגיל מתיחת קו רציף (Ghosting) ושליטה בלחץ",
        "זוהה קושי ברציפות הקו או בלחץ העיפרון, ולכן נבחר תרגיל קווים רציפים בין נקודות.",
    ),
    "basic_shapes": (
        "basic_shapes_axis_ellipses",
        "תרגיל בניית גליל/קובייה סביב ציר סימטריה",
        "זוהה קושי בתחושת הנפח בצורות בסיסיות, ולכן נבחר תרגיל בניית ציר סימטריה ואליפסות.",
    ),
    "observation": (
        "observation_negative_space",
        "תרגיל התבוננות בזוויות ובחלל שלילי",
        "זוהה קושי בתצפית מדויקת, ולכן נבחר תרגיל השוואת זוויות וחלל שלילי.",
    ),
    "composition": (
        "composition_rule_of_thirds",
        "תרגיל סקיצות ממוזערות (Thumbnails) ואיזון בדף",
        "זוהה קושי באיזון הקומפוזיציה, ולכן נבחר תרגיל מיקום ומוקד עניין בשלישים.",
    ),
    "textures": (
        "textures_terminator_focus",
        "תרגיל אפיון חומר באזור המעבר (Terminator)",
        "זוהה מרקם שמטשטש את הנפח, ולכן נבחר תרגיל ריכוז מרקם בקו המעבר שבין אור לצל.",
    ),
}

BREAKDOWN_STEPS_BY_SKILL: dict[str, list[str]] = {
    "proportion": [
        "שלב 1: צייר רק מלבן מעטפת חיצוני ביחס הגובה-רוחב המדויק (ללא פרטים).",
        "שלב 2: סמן קו אמצע אופקי וקו אמצע אנכי לבדיקת מיקום החלקים.",
        "שלב 3: הוסף את קווי המתאר הפנימיים רק לאחר אישור היחסים.",
    ],
    "perspective": [
        "שלב 1: שרטט קו אופק ישר אחד וסמן עליו נקודת מגוז בולטת.",
        "שלב 2: צייר פאה קדמית מלבנית ישרה בלבד.",
        "שלב 3: חבר בבהירות את ארבע הפינות אל נקודת המגוז וחתוך את עומק הקובייה.",
    ],
    "perspective.one_point": [
        "שלב 1: שרטט קו אופק ונקודת מגוז אחת במרכז.",
        "שלב 2: צייר ריבוע חזיתי ישר.",
        "שלב 3: משוך קווי עזר חלשים מכל פינה אל נקודת המגוז וסגור את הדופן האחורית.",
    ],
    "perspective.two_point": [
        "שלב 1: שרטט קו אופק ושתי נקודות מגוז בקצוות הרחוקים של הדף.",
        "שלב 2: צייר רק קו אנכי קדמי אחד (הפינה הקרובה).",
        "שלב 3: חבר את קצות האנך אל שתי נקודות המגוז ורק אז סגור שני אנכים צדדיים.",
    ],
    "light_and_shadow": [
        "שלב 1: צייר חץ ברור המציין מאיפה מגיע מקור האור היחיד.",
        "שלב 2: השאר את הפאה הפונה לאור לבנה לגמרי ומלא את הפאה הנגדית בטון אחיד אחד.",
        "שלב 3: הוסף צל מוטל בכיוון המנוגד למקור האור.",
    ],
    "basic_shapes": [
        "שלב 1: צייר קו ציר אנכי חלש במרכז הצורה.",
        "שלב 2: צייר אליפסה אחת רחבה וסימטרית מעל ומתחת לציר.",
        "שלב 3: חבר את קצות האליפסות בקווים ישרים ורק אז הדגש את קו המתאר.",
    ],
    "line_control": [
        "שלב 1: סמן שתי נקודות קרובות (5 ס\"מ) בלבד.",
        "שלב 2: בצע תנועת 'Ghosting' פעמיים באוויר מעל הדף מהכתף.",
        "שלב 3: מתח קו אחד מהיר-בינוני ברציפות מבלי לעצור באמצע.",
    ],
}


class DecisionEngine:
    """Deterministic, auditable rule-based pedagogical decision engine."""

    def decide(
        self,
        *,
        assessment: AssessmentOutput,
        skill_history: dict[str, list[float]],
        attempt_number: int = 1,
        repeated_difficulty_skills: list[str] | None = None,
        student_experience_level: str = "beginner",
    ) -> PedagogicalDecision:
        # Normalize history keys to canonical Skill Graph IDs
        norm_history: dict[str, list[float]] = {}
        for raw_k, scores in skill_history.items():
            canon = normalize_skill_id(raw_k)
            norm_history.setdefault(canon, []).extend(scores)

        # Include current assessment scores in evaluation view
        current_scores: dict[str, float] = {}
        for sa in assessment.skill_assessments:
            canon = normalize_skill_id(sa.skill_id)
            current_scores[canon] = sa.score
            norm_history.setdefault(canon, []).append(sa.score)

        # Rule 1: Unreadable image -> explicit photo retake
        if assessment.image_quality_status in ("blurry", "poor_lighting", "distorted_angle", "occluded"):
            return PedagogicalDecision(
                rule_id="RULE_UNREADABLE_IMAGE",
                action="retake_photo",
                target_skill_id="observation",
                recommended_exercise_id="retake_clear_photo",
                recommended_exercise_title="צילום מחדש של הציור בתנאים ברורים",
                rationale_he=assessment.image_quality_issue
                or "איכות הצילום אינה מאפשרת אבחון אמין, ולכן המערכת לא תיתן ציון ותבקש צילום ברור.",
                evidence_summary=[f"image_quality_status={assessment.image_quality_status}"],
                confidence=0.95,
            )

        # Determine primary target skill
        target_skill_id = self._pick_primary_skill(assessment)

        # Rule 2: Uncertainty / clarification needed -> targeted diagnostic check
        avg_conf = self._avg_confidence(assessment)
        if assessment.requires_clarification or (avg_conf < 0.50 and not assessment.improvement_findings):
            return PedagogicalDecision(
                rule_id="RULE_UNCERTAINTY_DIAGNOSTIC",
                action="diagnostic_check",
                target_skill_id=target_skill_id,
                recommended_exercise_id=f"diagnostic_{target_skill_id}",
                recommended_exercise_title="בדיקה אבחונית ממוקדת להבהרת המטרה",
                rationale_he="רמת הוודאות באבחון נמוכה או חסר הקשר לתרגיל, ולכן יש לבצע צעד אבחוני ממוקד לפני החלטת התקדמות.",
                evidence_summary=[f"avg_confidence={avg_conf:.2f}", *assessment.uncertainties[:2]],
                confidence=round(avg_conf, 3),
            )

        # Detect recurring difficulty across canonical IDs & explicit repeated list
        repeated_norm = {normalize_skill_id(s) for s in (repeated_difficulty_skills or [])}
        target_scores = norm_history.get(target_skill_id, [])
        is_recurring_hist, rec_label = detect_recurring_difficulty(target_scores)
        has_recurring_finding = any(
            f.recurrence_type == "recurring" and normalize_skill_id(f.category) == target_skill_id
            for f in assessment.improvement_findings
        )
        is_recurring = is_recurring_hist or has_recurring_finding or (target_skill_id in repeated_norm)

        # Rule 3: Recurring difficulty -> break task down + alternative explanation
        if is_recurring:
            ex_id, ex_title, _ = SKILL_TO_EXERCISE.get(
                target_skill_id,
                ("focused_breakdown_drill", "תרגיל מפורק לשלבי בסיס", ""),
            )
            breakdown = BREAKDOWN_STEPS_BY_SKILL.get(
                target_skill_id,
                [
                    "שלב 1: בצע רק את שלד הבנייה הבהיר ללא פרטים.",
                    "שלב 2: בדוק נקודת תורפה אחת בלבד מול הדגמת התיקון.",
                    "שלב 3: חזור על תרגיל קצר של 5 דקות והשווה לניסיון הקודם.",
                ],
            )
            return PedagogicalDecision(
                rule_id="RULE_RECURRING_DIFFICULTY_BREAKDOWN",
                action="alternative_explanation",
                target_skill_id=target_skill_id,
                recommended_exercise_id=f"{ex_id}_breakdown",
                recommended_exercise_title=f"פירוק משימה והסבר חלופי: {ex_title}",
                rationale_he=(
                    f"זוהה קושי חוזר במיומנות {self._skill_name_he(target_skill_id)} "
                    f"(היסטוריית ציונים נמוכים מתמשכת). במקום לחזור על אותו תרגיל, נפרק את המשימה לשלבים קטנים ונשתמש בהסבר חלופי."
                ),
                evidence_summary=[
                    f"target_skill={target_skill_id}",
                    f"recurrence={rec_label}",
                    f"recent_scores={[round(s, 2) for s in target_scores[-3:]]}",
                ],
                confidence=round(max(0.70, avg_conf), 3),
                breakdown_steps=breakdown,
                should_advance_stage=False,
            )

        # Rule 4: Proven mastery -> advance stage
        mastery_eval = evaluate_skill_mastery(target_skill_id, target_scores)
        primary_score = current_scores.get(target_skill_id, mastery_eval["latest_score"])
        node = get_skill(target_skill_id)
        min_mastery = node.mastery_min_score if node else 0.72
        all_current_ok = bool(current_scores) and all(s >= (min_mastery - 0.04) for s in current_scores.values())
        proven_mastery = (
            mastery_eval["mastered"]
            or (attempt_number >= 2 and primary_score >= min_mastery and all_current_ok)
            or (student_experience_level == "advanced" and primary_score >= 0.78 and all_current_ok)
        )
        if proven_mastery:
            return PedagogicalDecision(
                rule_id="RULE_MASTERY_ADVANCE",
                action="advance",
                target_skill_id=target_skill_id,
                recommended_exercise_id=f"advance_from_{target_skill_id}",
                recommended_exercise_title="מעבר לשלב הבא במסלול האישי",
                rationale_he=(
                    f"הוכחה שליטה עקבית במיומנות {self._skill_name_he(target_skill_id)} "
                    f"(ציון אחרון {primary_score:.2f} בניסיון {attempt_number}, ללא קושי חוזר). ניתן להתקדם לשלב הבא."
                ),
                evidence_summary=[
                    f"target_skill={target_skill_id}",
                    f"latest_score={primary_score:.2f}",
                    f"attempt_number={attempt_number}",
                    f"mastered={mastery_eval['mastered']}",
                ],
                confidence=round(avg_conf, 3),
                should_advance_stage=True,
            )

        # Rule 5..12: Specific difficulty -> targeted corrective exercise rule
        rule_id_map = {
            "proportion": "RULE_PROPORTION_RATIO_DRILL",
            "perspective": "RULE_PERSPECTIVE_VANISHING_POINT",
            "perspective.one_point": "RULE_PERSPECTIVE_1PT_VANISHING_POINT",
            "perspective.two_point": "RULE_PERSPECTIVE_2PT_VANISHING_POINT",
            "perspective.three_point": "RULE_PERSPECTIVE_3PT_VANISHING_POINT",
            "light_and_shadow": "RULE_SHADING_SINGLE_LIGHT",
            "line_control": "RULE_LINE_CONTROL_DRILL",
            "basic_shapes": "RULE_BASIC_SHAPES_VOLUME",
            "observation": "RULE_OBSERVATION_ANGLES",
            "composition": "RULE_COMPOSITION_THUMBNAILS",
            "textures": "RULE_TEXTURES_EDGES",
        }
        rule_id = rule_id_map.get(target_skill_id, "RULE_TARGETED_SKILL_PRACTICE")
        ex_id, ex_title, rationale_he = SKILL_TO_EXERCISE.get(
            target_skill_id,
            (
                f"practice_{target_skill_id}",
                f"תרגיל ממוקד במיומנות {self._skill_name_he(target_skill_id)}",
                f"זוהה מוקד לשיפור במיומנות {self._skill_name_he(target_skill_id)}, ולכן נבחר תרגיל תיקון ממוקד לפני התקדמות.",
            ),
        )
        return PedagogicalDecision(
            rule_id=rule_id,
            action="practice_more",
            target_skill_id=target_skill_id,
            recommended_exercise_id=ex_id,
            recommended_exercise_title=ex_title,
            rationale_he=rationale_he,
            evidence_summary=[
                f"target_skill={target_skill_id}",
                f"latest_score={primary_score:.2f}",
                f"attempt_number={attempt_number}",
            ],
            confidence=round(avg_conf, 3),
            breakdown_steps=BREAKDOWN_STEPS_BY_SKILL.get(target_skill_id, []),
            should_advance_stage=False,
        )

    def _pick_primary_skill(self, assessment: AssessmentOutput) -> str:
        if assessment.primary_improvement_id:
            for finding in assessment.improvement_findings:
                if finding.finding_id == assessment.primary_improvement_id:
                    return normalize_skill_id(finding.category)
        if assessment.improvement_findings:
            return normalize_skill_id(assessment.improvement_findings[0].category)
        if assessment.skill_assessments:
            lowest = min(assessment.skill_assessments, key=lambda item: item.score)
            return normalize_skill_id(lowest.skill_id)
        return "line_control"

    def _avg_confidence(self, assessment: AssessmentOutput) -> float:
        vals = [
            *[f.confidence for f in assessment.improvement_findings],
            *[sa.confidence for sa in assessment.skill_assessments],
        ]
        if not vals:
            return 0.4
        return sum(vals) / len(vals)

    def _skill_name_he(self, skill_id: str) -> str:
        node = get_skill(skill_id)
        return node.name_he if node else skill_id
