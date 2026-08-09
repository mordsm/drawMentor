from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent, validate_teaching_output
from drawmentor.contracts import AgentContext, AgentRequest
from drawmentor.db import models
from drawmentor.feedback_quality import validate_feedback_quality
from drawmentor.schemas.api import FeedbackRequest, FeedbackResponse
from drawmentor.schemas.assessment import AssessmentInput, ImageReference, StudentSnapshot
from drawmentor.schemas.teaching import TeachingInput, TeachingPreferences


@dataclass
class DrawingFeedbackWorkflow:
    db: Session
    assessment_agent: AssessmentAgent
    teaching_agent: TeachingAgent

    async def run(self, command: FeedbackRequest) -> FeedbackResponse:
        existing = self._existing_feedback(command.request_id)
        if existing:
            return existing

        trace_id = f"trace_{uuid4().hex}"
        drawing = self.db.get(models.Drawing, command.drawing_id)
        if drawing is None:
            return FeedbackResponse(
                request_id=command.request_id,
                trace_id=trace_id,
                status="drawing_not_found",
                warnings=[f"Drawing not found: {command.drawing_id}"],
            )
        student = self.db.get(models.Student, command.student_id)
        if student is None:
            return FeedbackResponse(
                request_id=command.request_id,
                trace_id=trace_id,
                status="student_not_found",
                warnings=[f"Student not found: {command.student_id}"],
            )

        context = AgentContext(
            request_id=command.request_id,
            trace_id=trace_id,
            student_id=command.student_id,
            session_id=f"session_{uuid4().hex}",
        )
        assessment_input = AssessmentInput(
            drawing=ImageReference(
                image_id=drawing.id,
                storage_url=drawing.image_path,
                mime_type=drawing.mime_type,
            ),
            task_description=command.task_description or drawing.task_description,
            student_intent=command.student_intent or drawing.student_intent,
            light_source_position=command.light_source_position,
            medium=drawing.medium,
            requested_categories=command.requested_categories,
            student=StudentSnapshot(
                experience_level=student.experience_level,
                preferred_medium=drawing.medium,
                previous_skill_scores={},
            ),
        )
        assessment_response = await self.assessment_agent.execute(
            AgentRequest(context=context, payload=assessment_input)
        )
        assessment_output = assessment_response.payload
        assessment_row = self._persist_assessment(command, drawing, assessment_response.confidence, assessment_output)
        self._persist_skill_observations(student, drawing, assessment_output)

        if assessment_output.requires_clarification:
            return FeedbackResponse(
                request_id=command.request_id,
                trace_id=trace_id,
                status="clarification_required",
                assessment=assessment_output,
                clarification_question=assessment_output.clarification_question,
                warnings=assessment_response.warnings,
            )

        teaching_input = TeachingInput(
            assessment=assessment_output,
            preferences=TeachingPreferences(
                max_feedback_points=2,
                detail_level=student.preferred_feedback_length,
                tone=student.preferred_tone,
                response_language="english" if command.response_language == "english" else "hebrew",
                student_level=student.experience_level,
            ),
        )
        teaching_response = await self.teaching_agent.execute(AgentRequest(context=context, payload=teaching_input))
        validation_warnings = validate_teaching_output(
            teaching_response.payload, assessment_output, teaching_input.preferences
        )
        quality_warnings = validate_feedback_quality(teaching_response.payload, command.light_source_position)
        warnings = assessment_response.warnings + teaching_response.warnings + validation_warnings + quality_warnings
        if quality_warnings:
            return FeedbackResponse(
                request_id=command.request_id,
                trace_id=trace_id,
                status="feedback_quality_failed",
                assessment=assessment_output,
                teaching=None,
                warnings=warnings,
            )
        if validation_warnings:
            return FeedbackResponse(
                request_id=command.request_id,
                trace_id=trace_id,
                status="teaching_validation_failed",
                assessment=assessment_output,
                teaching=teaching_response.payload,
                warnings=warnings,
            )

        self._persist_teaching(command.request_id, assessment_row.id, teaching_response.confidence, teaching_response.payload)
        return FeedbackResponse(
            request_id=command.request_id,
            trace_id=trace_id,
            status="success",
            assessment=assessment_output,
            teaching=teaching_response.payload,
            warnings=warnings,
        )

    def _existing_feedback(self, request_id: str) -> FeedbackResponse | None:
        row = self.db.scalar(select(models.TeachingFeedback).where(models.TeachingFeedback.request_id == request_id))
        if row is None:
            return None
        assessment = self.db.get(models.Assessment, row.assessment_id)
        return FeedbackResponse(
            request_id=request_id,
            trace_id="duplicate_request",
            status="duplicate",
            assessment=assessment.payload_json if assessment else None,
            teaching=row.payload_json,
            warnings=["Duplicate request_id; returned persisted feedback."],
        )

    def _persist_assessment(
        self,
        command: FeedbackRequest,
        drawing: models.Drawing,
        confidence: float,
        payload,
    ) -> models.Assessment:
        existing = self.db.scalar(select(models.Assessment).where(models.Assessment.request_id == command.request_id))
        if existing:
            return existing
        row = models.Assessment(
            id=f"assessment_{uuid4().hex}",
            request_id=command.request_id,
            drawing_id=drawing.id,
            payload_json=payload.model_dump(mode="json"),
            confidence=confidence,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def _persist_teaching(self, request_id: str, assessment_id: str, confidence: float, payload) -> models.TeachingFeedback:
        row = models.TeachingFeedback(
            id=f"teaching_{uuid4().hex}",
            request_id=request_id,
            assessment_id=assessment_id,
            payload_json=payload.model_dump(mode="json"),
            confidence=confidence,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def _persist_skill_observations(self, student: models.Student, drawing: models.Drawing, assessment_output) -> None:
        for skill in assessment_output.skill_assessments:
            row = models.StudentSkillObservation(
                id=f"skill_{uuid4().hex}",
                student_id=student.id,
                drawing_id=drawing.id,
                skill_id=skill.skill_id,
                score=skill.score,
                confidence=skill.confidence,
                evidence_finding_ids=skill.evidence_finding_ids,
            )
            self.db.add(row)
        self.db.commit()
