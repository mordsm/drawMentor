from __future__ import annotations

import asyncio
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.db.models import Base, Drawing, Student, TeachingFeedback
from drawmentor.model_provider import MockModelProvider
from drawmentor.contracts import AgentResponse
from drawmentor.schemas.api import FeedbackRequest
from drawmentor.schemas.teaching import Exercise, FeedbackPoint, TeachingOutput
from drawmentor.workflow import DrawingFeedbackWorkflow


def test_workflow_persists_successful_feedback() -> None:
    asyncio.run(async_workflow_persists_successful_feedback())


async def async_workflow_persists_successful_feedback() -> None:
    db = make_db()
    workflow = make_workflow(db)

    response = await workflow.run(
        FeedbackRequest(
            request_id="req-1",
            student_id="student-1",
            drawing_id="drawing-1",
            requested_categories=["perspective", "light_and_shadow", "form"],
        )
    )

    assert response.status == "success"
    assert response.assessment is not None
    assert response.teaching is not None
    assert db.query(TeachingFeedback).count() == 1

    duplicate = await workflow.run(
        FeedbackRequest(
            request_id="req-1",
            student_id="student-1",
            drawing_id="drawing-1",
            requested_categories=["perspective"],
        )
    )
    assert duplicate.status == "duplicate"


def test_workflow_returns_clarification_without_teaching() -> None:
    asyncio.run(async_workflow_returns_clarification_without_teaching())


async def async_workflow_returns_clarification_without_teaching() -> None:
    db = make_db(student_intent=None)
    workflow = make_workflow(db)

    response = await workflow.run(
        FeedbackRequest(
            request_id="req-clarify",
            student_id="student-1",
            drawing_id="drawing-1",
            requested_categories=["perspective"],
        )
    )

    assert response.status == "clarification_required"
    assert response.clarification_question
    assert response.assessment is not None
    assert response.teaching is None
    assert db.query(TeachingFeedback).count() == 0


def test_workflow_handles_missing_records() -> None:
    asyncio.run(async_workflow_handles_missing_records())


async def async_workflow_handles_missing_records() -> None:
    db = make_db()
    workflow = make_workflow(db)

    missing_drawing = await workflow.run(
        FeedbackRequest(request_id="req-missing-drawing", student_id="student-1", drawing_id="missing")
    )
    missing_student = await workflow.run(
        FeedbackRequest(request_id="req-missing-student", student_id="missing", drawing_id="drawing-1")
    )

    assert missing_drawing.status == "drawing_not_found"
    assert missing_student.status == "student_not_found"


def test_workflow_rejects_invalid_teaching_output() -> None:
    asyncio.run(async_workflow_rejects_invalid_teaching_output())


async def async_workflow_rejects_invalid_teaching_output() -> None:
    db = make_db()
    workflow = DrawingFeedbackWorkflow(
        db=db,
        assessment_agent=AssessmentAgent(MockModelProvider()),
        teaching_agent=InvalidTeachingAgent(),
    )

    response = await workflow.run(
        FeedbackRequest(
            request_id="req-invalid-teaching",
            student_id="student-1",
            drawing_id="drawing-1",
            requested_categories=["perspective", "light_and_shadow"],
        )
    )

    assert response.status == "teaching_validation_failed"
    assert any("unknown finding" in warning.lower() for warning in response.warnings)
    assert db.query(TeachingFeedback).count() == 0


def test_workflow_blocks_physically_inconsistent_feedback() -> None:
    asyncio.run(async_workflow_blocks_physically_inconsistent_feedback())


async def async_workflow_blocks_physically_inconsistent_feedback() -> None:
    db = make_db()
    workflow = DrawingFeedbackWorkflow(
        db=db,
        assessment_agent=AssessmentAgent(MockModelProvider()),
        teaching_agent=ContradictoryLightTeachingAgent(),
    )

    response = await workflow.run(
        FeedbackRequest(
            request_id="req-light-quality",
            student_id="student-1",
            drawing_id="drawing-1",
            light_source_position="upper left front",
            requested_categories=["light_and_shadow"],
        )
    )

    assert response.status == "feedback_quality_failed"
    assert response.teaching is None
    assert any("Light/shadow contradiction" in warning for warning in response.warnings)
    assert db.query(TeachingFeedback).count() == 0


def make_db(*, student_intent: str | None = "I wanted a 3D cube."):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    db.add(Student(id="student-1", experience_level="beginner", preferred_feedback_length="brief"))
    db.add(
        Drawing(
            id="drawing-1",
            student_id="student-1",
            image_path="data/images/drawing-1.jpg",
            storage_url="/images/drawing-1.jpg",
            mime_type="image/jpeg",
            task_description="Draw a cube.",
            student_intent=student_intent,
            medium="pencil",
        )
    )
    db.commit()
    return db


def make_workflow(db) -> DrawingFeedbackWorkflow:
    provider = MockModelProvider()
    return DrawingFeedbackWorkflow(
        db=db,
        assessment_agent=AssessmentAgent(provider),
        teaching_agent=TeachingAgent(provider),
    )


class InvalidTeachingAgent:
    async def execute(self, request) -> AgentResponse[TeachingOutput]:
        output = TeachingOutput(
            strength=None,
            primary_improvement=FeedbackPoint(
                finding_id="invented-finding",
                title="Invented issue",
                explanation="This should fail validation.",
                practical_action="Do something unrelated.",
            ),
            exercise=Exercise(
                title="Invalid exercise",
                duration_minutes=10,
                target_skill_ids=["invented.skill"],
                steps=["Practice an invented issue."],
                success_criteria=["It exists."],
            ),
            assessment_finding_ids_used=["invented-finding"],
        )
        return AgentResponse(
            agent_name="InvalidTeachingAgent",
            status="success",
            payload=output,
            confidence=0.5,
            warnings=[],
            evidence=[],
        )


class ContradictoryLightTeachingAgent:
    async def execute(self, request) -> AgentResponse[TeachingOutput]:
        output = TeachingOutput(
            strength=None,
            primary_improvement=FeedbackPoint(
                finding_id="finding-improve-1",
                title="Shading correction",
                explanation="Use the light source.",
                practical_action="Put the darkest shadow on the left face.",
            ),
            exercise=Exercise(
                title="Light study",
                duration_minutes=10,
                target_skill_ids=["perspective.basic"],
                steps=["Darken the left face."],
                success_criteria=["The left face is darkest."],
            ),
            assessment_finding_ids_used=["finding-improve-1"],
        )
        return AgentResponse(
            agent_name="ContradictoryLightTeachingAgent",
            status="success",
            payload=output,
            confidence=0.5,
            warnings=[],
            evidence=[],
        )
