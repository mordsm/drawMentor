from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from drawmentor.schemas.assessment import AssessmentOutput, VisualFinding
from drawmentor.skill_graph import normalize_skill_id


@dataclass
class InterventionDecision:
    intervene: bool
    reason: str
    intervention_type: str  # "none" | "proactive_correction" | "fix_verified" | "retake_notice"
    short_message_he: str | None = None
    speech_text_he: str | None = None
    show_demo: bool = False
    demo_skill_id: str | None = None
    target_finding_id: str | None = None
    fix_verified: bool = False
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "intervene": self.intervene,
            "reason": self.reason,
            "intervention_type": self.intervention_type,
            "short_message_he": self.short_message_he,
            "speech_text_he": self.speech_text_he,
            "show_demo": self.show_demo,
            "demo_skill_id": self.demo_skill_id,
            "target_finding_id": self.target_finding_id,
            "fix_verified": self.fix_verified,
            "details": self.details,
        }


CONFIDENCE_THRESHOLD_BY_FREQ: dict[str, float] = {
    "low": 0.78,
    "medium": 0.65,
    "high": 0.58,
}


class PedagogicalController:
    """Decides WHEN to intervene and WHEN to stay silent during live coaching."""

    def decide_intervention(
        self,
        *,
        assessment: AssessmentOutput,
        step_goal: str,
        target_skill_id: str,
        previous_finding_keys: list[str],
        pending_fix_category: str | None,
        feedback_frequency: str = "medium",
        is_muted: bool = False,
        student_activity_state: str = "drawing",  # "drawing" | "focused_drawing" | "paused_for_check"
    ) -> InterventionDecision:
        # 1. If image unreadable / clarification needed -> short notice only
        if assessment.requires_clarification:
            msg = assessment.clarification_question or "לא הצלחתי לראות בבירור את הדף — נסה לייצב את המצלמה."
            return InterventionDecision(
                intervene=False,
                reason="clarification_or_unreadable",
                intervention_type="retake_notice",
                short_message_he=msg,
                speech_text_he=None if is_muted else msg,
            )

        # 2. Check if we were waiting for a fix verification
        if pending_fix_category:
            pending_canon = normalize_skill_id(pending_fix_category)
            still_has_high_or_med = any(
                normalize_skill_id(f.category) == pending_canon and f.severity in ("medium", "high")
                for f in assessment.improvement_findings
            )
            matching_score = next(
                (sa.score for sa in assessment.skill_assessments if normalize_skill_id(sa.skill_id) == pending_canon),
                None,
            )
            if not still_has_high_or_med or (matching_score is not None and matching_score >= 0.72):
                praise = "יפה מאוד! התיקון שביצעת שיפר בבירור את הקו והמבנה. אפשר להמשיך לשלב הבא."
                return InterventionDecision(
                    intervene=True,
                    reason="fix_verified_improved",
                    intervention_type="fix_verified",
                    short_message_he=praise,
                    speech_text_he=None if is_muted else praise,
                    show_demo=False,
                    fix_verified=True,
                    details={"verified_skill": pending_canon, "score": matching_score},
                )

        # 3. Evaluate primary actionable finding
        primary = self._pick_primary_finding(assessment)
        if primary is None:
            return InterventionDecision(
                intervene=False,
                reason="no_actionable_finding",
                intervention_type="none",
            )

        min_conf = CONFIDENCE_THRESHOLD_BY_FREQ.get(feedback_frequency, 0.65)
        if primary.confidence < min_conf:
            return InterventionDecision(
                intervene=False,
                reason="low_confidence_suppress",
                intervention_type="none",
                details={"confidence": primary.confidence, "threshold": min_conf},
            )

        # 4. Respect focused drawing: stay quiet unless finding is high severity or student paused to check
        if student_activity_state == "focused_drawing" and primary.severity != "high":
            return InterventionDecision(
                intervene=False,
                reason="student_focused_no_critical_issue",
                intervention_type="none",
                details={"severity": primary.severity},
            )

        # 5. Avoid repeating the exact same finding back-to-back without a new fix attempt
        finding_key = f"{normalize_skill_id(primary.category)}:{primary.severity}:{primary.observation[:36]}"
        if finding_key in previous_finding_keys and student_activity_state != "paused_for_check":
            return InterventionDecision(
                intervene=False,
                reason="duplicate_finding_suppressed",
                intervention_type="none",
                details={"finding_key": finding_key},
            )

        # 6. Trigger brief, focused proactive correction (1 point only!)
        canon_skill = normalize_skill_id(primary.category or target_skill_id)
        short_msg = f"טיפ קצר לשלב הנוכחי ({step_goal[:40]}): {primary.observation} נסה לעצור רגע ולתקן נקודה זו."
        speech_msg = None if is_muted else f"עצור רגע לבדיקה קצרה: {primary.observation} בדוק את קו העזר ותקן לפני שממשיכים."
        return InterventionDecision(
            intervene=True,
            reason="actionable_evidence_detected",
            intervention_type="proactive_correction",
            short_message_he=short_msg,
            speech_text_he=speech_msg,
            show_demo=True,
            demo_skill_id=canon_skill,
            target_finding_id=primary.finding_id,
            details={"finding_key": finding_key, "confidence": primary.confidence, "severity": primary.severity},
        )

    def _pick_primary_finding(self, assessment: AssessmentOutput) -> VisualFinding | None:
        if assessment.primary_improvement_id:
            for f in assessment.improvement_findings:
                if f.finding_id == assessment.primary_improvement_id:
                    return f
        if assessment.improvement_findings:
            return assessment.improvement_findings[0]
        return None
