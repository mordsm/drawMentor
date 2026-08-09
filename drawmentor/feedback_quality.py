from __future__ import annotations

import re

from drawmentor.schemas.teaching import TeachingOutput


LEFT_TERMS = {"left", "שמאל", "השמאלית", "שמאלית"}
FRONT_TERMS = {"front", "קדמי", "קדמית", "הקדמית", "חזית", "החזית", "מקדימה"}
RIGHT_TERMS = {"right", "ימין", "ימנית", "הימנית"}
DARK_WORDS = r"(?:dark|darken|darkest|shadow|shade|shaded|צל|להכהות|הכהה|כהה|מוצל|מוצלת)"
LEFT_FACE_WORDS = r"(?:left(?:[- ]facing)? (?:face|plane|side)|(?:הפאה|הצד|המישור)? ?(?:השמאלית|שמאלית|שמאל))"
RIGHT_FACE_WORDS = r"(?:right(?:[- ]facing)? (?:face|plane|side)|(?:הפאה|הצד|המישור)? ?(?:הימנית|ימנית|ימין))"
FRONT_FACE_WORDS = r"(?:front(?:[- ]facing)? (?:face|plane|side)|(?:הפאה|הצד|המישור)? ?(?:הקדמית|קדמית|קדמי|חזית))"
CAST_SHADOW_TERMS = {"cast shadow", "צל נופל", "צל מוטל"}


def validate_feedback_quality(output: TeachingOutput, light_source_position: str | None) -> list[str]:
    warnings: list[str] = []
    normalized_light = _tokens(light_source_position or "")
    if not normalized_light:
        return warnings

    feedback_text = _teaching_text(output)
    feedback_tokens = _tokens(feedback_text)

    if _has_upper_left_front_light(normalized_light):
        if _mentions_dark_face(feedback_text, LEFT_FACE_WORDS):
            warnings.append(
                "Light/shadow contradiction: upper-left-front light should not make the left-facing plane the darkest side."
            )
        if _mentions_dark_face(feedback_text, FRONT_FACE_WORDS):
            warnings.append(
                "Light/shadow contradiction: upper-left-front light should not make the front-facing plane the darkest side."
            )
        if _mentions_shadow_toward_light(feedback_text, "left"):
            warnings.append(
                "Light/shadow contradiction: a cast shadow should travel away from an upper-left-front light source."
            )

    if _has_upper_right_front_light(normalized_light):
        if _mentions_dark_face(feedback_text, RIGHT_FACE_WORDS):
            warnings.append(
                "Light/shadow contradiction: upper-right-front light should not make the right-facing plane the darkest side."
            )
        if _mentions_dark_face(feedback_text, FRONT_FACE_WORDS):
            warnings.append(
                "Light/shadow contradiction: upper-right-front light should not make the front-facing plane the darkest side."
            )
        if _mentions_shadow_toward_light(feedback_text, "right"):
            warnings.append(
                "Light/shadow contradiction: a cast shadow should travel away from an upper-right-front light source."
            )

    return warnings


def _teaching_text(output: TeachingOutput) -> str:
    points = [output.primary_improvement]
    if output.strength:
        points.append(output.strength)
    if output.optional_additional_point:
        points.append(output.optional_additional_point)
    parts = []
    for point in points:
        parts.extend([point.title, point.explanation, point.practical_action])
    parts.extend([output.exercise.title, *output.exercise.steps, *output.exercise.success_criteria])
    return "\n".join(parts)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[\w\u0590-\u05ff]+", text.lower()))


def _has_upper_left_front_light(tokens: set[str]) -> bool:
    return _has_any(tokens, {"upper", "above", "top", "עליון", "מלמעלה", "למעלה"}) and _has_any(tokens, LEFT_TERMS) and _has_any(tokens, FRONT_TERMS)


def _has_upper_right_front_light(tokens: set[str]) -> bool:
    return _has_any(tokens, {"upper", "above", "top", "עליון", "מלמעלה", "למעלה"}) and _has_any(tokens, RIGHT_TERMS) and _has_any(tokens, FRONT_TERMS)


def _mentions_dark_face(text: str, face_pattern: str) -> bool:
    lowered = text.lower()
    return bool(
        re.search(f"{DARK_WORDS}.{{0,48}}{face_pattern}", lowered)
        or re.search(
            f"{face_pattern}.{{0,18}}(?:is|be|as|should be|תהיה|יהיה|בתור|כ).{{0,18}}{DARK_WORDS}",
            lowered,
        )
    )


def _mentions_shadow_toward_light(text: str, side: str) -> bool:
    lowered = text.lower()
    if not any(term in lowered for term in CAST_SHADOW_TERMS):
        return False
    if side == "left":
        return "to the left" in lowered or "שמאלה" in lowered or "לשמאל" in lowered
    return "to the right" in lowered or "ימינה" in lowered or "לימין" in lowered


def _has_any(tokens: set[str], candidates: set[str]) -> bool:
    return bool(tokens & candidates)
