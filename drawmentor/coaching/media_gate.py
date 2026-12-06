from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from drawmentor.image_quality import (
    ImageQualityReport,
    analyze_image_quality,
    compute_frame_change_score,
    compute_frame_fingerprint,
)

COOLDOWN_BY_FREQUENCY: dict[str, float] = {
    "low": 18.0,
    "medium": 8.0,
    "high": 3.0,
}


@dataclass
class GateResult:
    should_analyze: bool
    suppression_reason: str | None
    frame_fingerprint: str
    change_score: float
    quality: ImageQualityReport
    user_notice_he: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class MediaGate:
    """Separates camera/frame validation, consent, change detection, and spam throttling from AI calls."""

    def __init__(self, *, min_change_threshold: float = 0.05) -> None:
        self.min_change_threshold = min_change_threshold

    def evaluate_frame(
        self,
        *,
        image_bytes: bytes,
        media_consent_granted: bool,
        session_status: str,
        previous_fingerprint: str | None,
        previous_bytes: bytes | None,
        seconds_since_last_analysis: float | None,
        feedback_frequency: str = "medium",
        image_quality_hint: str | None = None,
        client_metrics: dict[str, Any] | None = None,
        force_analyze: bool = False,
    ) -> GateResult:
        fingerprint = compute_frame_fingerprint(image_bytes)
        change_score = compute_frame_change_score(previous_bytes, image_bytes)
        quality = analyze_image_quality(
            image_bytes,
            image_quality_hint=image_quality_hint,
            client_metrics=client_metrics,
        )

        # 1. Explicit consent gate
        if not media_consent_granted:
            return GateResult(
                should_analyze=False,
                suppression_reason="consent_required",
                frame_fingerprint=fingerprint,
                change_score=change_score,
                quality=quality,
                user_notice_he="לא ניתן לנתח פריים מהמצלמה ללא אישור מפורש של התלמיד.",
            )

        # 2. Session pause/stop gate
        if session_status != "active":
            return GateResult(
                should_analyze=False,
                suppression_reason=f"session_{session_status}",
                frame_fingerprint=fingerprint,
                change_score=change_score,
                quality=quality,
                user_notice_he="הסשן מושהה או נעצר — אין ניתוח פריימים כרגע.",
            )

        # 3. Unreadable / blurry / occluded / poorly lit frame gate
        if not quality.is_readable:
            return GateResult(
                should_analyze=False,
                suppression_reason=f"poor_frame_{quality.status}",
                frame_fingerprint=fingerprint,
                change_score=change_score,
                quality=quality,
                user_notice_he=quality.issue_he
                or "הפריים אינו ברור מספיק (טשטוש, תאורה או הסתרת יד) — מדלג בלי לתת ציון שגוי.",
            )

        if force_analyze:
            return GateResult(
                should_analyze=True,
                suppression_reason=None,
                frame_fingerprint=fingerprint,
                change_score=change_score,
                quality=quality,
            )

        # 4. Exact duplicate frame prevention
        if previous_fingerprint is not None and fingerprint == previous_fingerprint:
            return GateResult(
                should_analyze=False,
                suppression_reason="duplicate_frame",
                frame_fingerprint=fingerprint,
                change_score=0.0,
                quality=quality,
            )

        # 5. Meaningful visual change threshold
        if previous_bytes is not None and change_score < self.min_change_threshold:
            return GateResult(
                should_analyze=False,
                suppression_reason="no_meaningful_change",
                frame_fingerprint=fingerprint,
                change_score=change_score,
                quality=quality,
            )

        # 6. Anti-spam cooldown gate
        cooldown = COOLDOWN_BY_FREQUENCY.get(feedback_frequency, 8.0)
        if seconds_since_last_analysis is not None and seconds_since_last_analysis < cooldown:
            return GateResult(
                should_analyze=False,
                suppression_reason="cooldown_active",
                frame_fingerprint=fingerprint,
                change_score=change_score,
                quality=quality,
                details={"cooldown_seconds": cooldown, "elapsed": round(seconds_since_last_analysis, 2)},
            )

        return GateResult(
            should_analyze=True,
            suppression_reason=None,
            frame_fingerprint=fingerprint,
            change_score=change_score,
            quality=quality,
        )
