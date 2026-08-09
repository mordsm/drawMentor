from __future__ import annotations

from drawmentor.model_provider import _response_format
from drawmentor.schemas.assessment import AssessmentOutput
from drawmentor.schemas.teaching import TeachingOutput


def test_openai_response_schema_is_strict() -> None:
    schema = _response_format(AssessmentOutput)["format"]["schema"]

    assert schema["additionalProperties"] is False
    assert schema["$defs"]["VisualFinding"]["additionalProperties"] is False
    assert schema["$defs"]["SkillAssessment"]["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert set(schema["$defs"]["VisualFinding"]["required"]) == set(
        schema["$defs"]["VisualFinding"]["properties"]
    )
    serialized = str(schema)
    assert "'default'" not in serialized
    assert "'title'" not in serialized


def test_openai_response_schema_keeps_real_title_properties() -> None:
    schema = _response_format(TeachingOutput)["format"]["schema"]
    feedback_point = schema["$defs"]["FeedbackPoint"]
    exercise = schema["$defs"]["Exercise"]

    assert "title" in feedback_point["properties"]
    assert "title" in feedback_point["required"]
    assert "title" in exercise["properties"]
    assert "title" in exercise["required"]
