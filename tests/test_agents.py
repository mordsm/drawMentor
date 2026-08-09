from __future__ import annotations

import asyncio

from drawmentor.agents.assessment import AssessmentAgent, build_assessment_system_prompt, build_assessment_user_prompt
from drawmentor.agents.teaching import TeachingAgent, build_teaching_system_prompt, validate_teaching_output
from drawmentor.contracts import AgentContext, AgentRequest
from drawmentor.model_provider import MockModelProvider
from drawmentor.schemas.assessment import AssessmentInput, ImageReference, StudentSnapshot
from drawmentor.schemas.teaching import TeachingInput, TeachingPreferences


def test_teaching_agent_references_only_assessment_findings() -> None:
    assessment = asyncio.run(async_assessment())
    teaching = asyncio.run(async_teaching(assessment))

    warnings = validate_teaching_output(
        teaching,
        assessment,
        TeachingPreferences(max_feedback_points=2, exercise_duration_minutes=10),
    )

    assert warnings == []
    valid_ids = {finding.finding_id for finding in assessment.strengths + assessment.improvement_findings}
    assert set(teaching.assessment_finding_ids_used) <= valid_ids


def test_assessment_agent_uses_non_mock_model_provider() -> None:
    response = asyncio.run(async_assessment_with_provider(FakeVisionProvider()))

    assert response.payload.detected_subject == "provider shape"
    assert "provider evidence" in response.evidence


def test_teaching_agent_uses_non_mock_model_provider() -> None:
    assessment = asyncio.run(async_assessment())
    response = asyncio.run(async_teaching_with_provider(assessment, FakeTextProvider()))

    assert response.payload.primary_improvement.title == "Provider teaching"
    assert response.evidence == ["finding-improve-1"]


def test_assessment_prompt_includes_light_source_position() -> None:
    payload = make_assessment_input(
        light_source_position="Upper left front, casting shadows down and to the right."
    )

    prompt = build_assessment_user_prompt(payload)

    assert "Intended light source: Upper left front" in prompt


def test_light_and_shadow_prompts_include_physics_guardrails() -> None:
    assessment_prompt = build_assessment_system_prompt()
    teaching_prompt = build_teaching_system_prompt()

    assert "rotated/upright preview" in assessment_prompt
    assert "Cast shadows must travel away from the light direction" in teaching_prompt
    assert "upper-left-front" in teaching_prompt


async def async_assessment():
    context = AgentContext(
        request_id="req-test",
        trace_id="trace-test",
        student_id="student-test",
        session_id="session-test",
    )
    payload = make_assessment_input(
        storage_url="/images/img-test.jpg",
        requested_categories=["perspective", "light_and_shadow", "form"],
    )
    response = await AssessmentAgent(MockModelProvider()).execute(AgentRequest(context=context, payload=payload))
    assert response.status == "success"
    return response.payload


async def async_assessment_with_provider(provider):
    context = AgentContext(
        request_id="req-provider",
        trace_id="trace-provider",
        student_id="student-test",
        session_id="session-test",
    )
    payload = make_assessment_input(
        storage_url="data/images/img-test.jpg",
        requested_categories=["perspective"],
        light_source_position="Upper left front.",
    )
    return await AssessmentAgent(provider).execute(AgentRequest(context=context, payload=payload))


def make_assessment_input(
    *,
    storage_url: str = "/images/img-test.jpg",
    requested_categories: list[str] | None = None,
    light_source_position: str | None = None,
) -> AssessmentInput:
    return AssessmentInput(
        drawing=ImageReference(
            image_id="img-test",
            storage_url=storage_url,
            mime_type="image/jpeg",
        ),
        task_description="Draw a cube with one light source.",
        student_intent="I wanted the cube to look three dimensional.",
        light_source_position=light_source_position,
        requested_categories=requested_categories or ["perspective", "light_and_shadow", "form"],
        student=StudentSnapshot(experience_level="beginner"),
    )


async def async_teaching(assessment):
    context = AgentContext(
        request_id="req-test",
        trace_id="trace-test",
        student_id="student-test",
        session_id="session-test",
    )
    payload = TeachingInput(
        assessment=assessment,
        preferences=TeachingPreferences(max_feedback_points=2, exercise_duration_minutes=10),
    )
    response = await TeachingAgent(MockModelProvider()).execute(AgentRequest(context=context, payload=payload))
    assert response.status == "success"
    return response.payload


async def async_teaching_with_provider(assessment, provider):
    context = AgentContext(
        request_id="req-teaching-provider",
        trace_id="trace-teaching-provider",
        student_id="student-test",
        session_id="session-test",
    )
    payload = TeachingInput(
        assessment=assessment,
        preferences=TeachingPreferences(max_feedback_points=2, exercise_duration_minutes=10),
    )
    return await TeachingAgent(provider).execute(AgentRequest(context=context, payload=payload))


class FakeVisionProvider:
    is_mock = False

    async def analyze_image(self, *, system_prompt, user_prompt, image_url, output_schema):
        return output_schema.model_validate(
            {
                "detected_subject": "provider shape",
                "strengths": [
                    {
                        "finding_id": "provider-strength",
                        "category": "perspective",
                        "observation": "Provider observation.",
                        "interpretation": "Provider interpretation.",
                        "severity": "info",
                        "confidence": 0.9,
                        "evidence": ["provider evidence"],
                    }
                ],
                "improvement_findings": [
                    {
                        "finding_id": "provider-improvement",
                        "category": "perspective",
                        "observation": "Provider improvement observation.",
                        "interpretation": "Provider improvement interpretation.",
                        "severity": "medium",
                        "confidence": 0.8,
                        "evidence": ["provider evidence"],
                    }
                ],
                "skill_assessments": [
                    {
                        "skill_id": "perspective.basic",
                        "score": 0.5,
                        "confidence": 0.8,
                        "evidence_finding_ids": ["provider-improvement"],
                    }
                ],
                "primary_strength_id": "provider-strength",
                "primary_improvement_id": "provider-improvement",
            }
        )

    async def generate_structured_text(self, *, system_prompt, user_prompt, output_schema):
        raise AssertionError("AssessmentAgent should not call generate_structured_text")


class FakeTextProvider:
    is_mock = False

    async def analyze_image(self, *, system_prompt, user_prompt, image_url, output_schema):
        raise AssertionError("TeachingAgent should not call analyze_image")

    async def generate_structured_text(self, *, system_prompt, user_prompt, output_schema):
        return output_schema.model_validate(
            {
                "strength": {
                    "finding_id": "finding-strength-1",
                    "title": "Provider strength",
                    "explanation": "Provider explanation.",
                    "practical_action": "Keep the readable value separation.",
                },
                "primary_improvement": {
                    "finding_id": "finding-improve-1",
                    "title": "Provider teaching",
                    "explanation": "Provider improvement explanation.",
                    "practical_action": "Adjust the cast shadow direction to match the chosen light source.",
                },
                "exercise": {
                    "title": "Provider light study",
                    "duration_minutes": 10,
                    "target_skill_ids": ["perspective.basic"],
                    "steps": ["Draw one cube and mark the light direction before shading."],
                    "success_criteria": ["The cast shadow points away from the light source."],
                },
                "assessment_finding_ids_used": ["finding-improve-1"],
            }
        )
