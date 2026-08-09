from __future__ import annotations

from drawmentor.feedback_quality import validate_feedback_quality
from drawmentor.schemas.teaching import Exercise, FeedbackPoint, TeachingOutput


def test_quality_validator_blocks_left_shadow_for_upper_left_front_light() -> None:
    output = make_teaching_output("Put the darkest shadow on the left face.")

    warnings = validate_feedback_quality(output, "upper left front")

    assert warnings
    assert "left-facing plane" in warnings[0]


def test_quality_validator_allows_right_shadow_for_upper_left_front_light() -> None:
    output = make_teaching_output("Keep the left face light and place the darkest value on the right face.")

    warnings = validate_feedback_quality(output, "upper left front")

    assert warnings == []


def test_quality_validator_blocks_hebrew_front_shadow_for_upper_left_front_light() -> None:
    output = make_teaching_output("הכהה את הפאה הקדמית כצל המרכזי.")

    warnings = validate_feedback_quality(output, "מלמעלה שמאל מקדימה")

    assert any("front-facing" in warning for warning in warnings)


def make_teaching_output(action: str) -> TeachingOutput:
    return TeachingOutput(
        strength=None,
        primary_improvement=FeedbackPoint(
            finding_id="finding-improve-1",
            title="Shading correction",
            explanation="Use the stated light source.",
            practical_action=action,
        ),
        exercise=Exercise(
            title="Cube light study",
            duration_minutes=10,
            target_skill_ids=["light_and_shadow.basic"],
            steps=["Draw one cube with a clear light side."],
            success_criteria=["The shadow sits opposite the light."],
        ),
        assessment_finding_ids_used=["finding-improve-1"],
    )
