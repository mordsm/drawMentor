from __future__ import annotations

import logging
import uuid
from typing import Literal

from sqlalchemy.orm import Session

from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.config import get_settings
from drawmentor.contracts import AgentContext, AgentRequest
from drawmentor.curriculum import get_lesson, score_to_rubric_level
from drawmentor.decision_engine import DecisionEngine
from drawmentor.feedback_quality import validate_feedback_quality
from drawmentor.repositories import DrawMentorRepository
from drawmentor.schemas.api import FeedbackRequest, FeedbackResponse
from drawmentor.schemas.assessment import AssessmentInput, AssessmentOutput, ImageReference, StudentSnapshot
from drawmentor.schemas.teaching import TeachingInput, TeachingOutput, TeachingPreferences
from drawmentor.svg_demos import build_skill_demonstration

logger = logging.getLogger(__name__)


class DrawingFeedbackWorkflow:
    def __init__(
        self,
        *,
        db: Session,
        assessment_agent: AssessmentAgent,
        teaching_agent: TeachingAgent,
        decision_engine: DecisionEngine | None = None,
    ) -> None:
        self.repo = DrawMentorRepository(db)
        self.assessment_agent = assessment_agent
        self.teaching_agent = teaching_agent
        self.decision_engine = decision_engine or DecisionEngine()

    def _provider_meta(self) -> tuple[str, bool, str | None]:
        provider = getattr(self.assessment_agent, "provider", None)
        is_mock = bool(getattr(provider, "is_mock", False))
        mode = "mock" if is_mock else "openai"
        model_name = "mock-deterministic" if is_mock else getattr(provider, "model", get_settings().openai_model)
        return mode, is_mock, model_name

    async def run(self, request: FeedbackRequest) -> FeedbackResponse:
        trace_id = f"trace_{uuid.uuid4().hex}"
        provider_mode, is_mock, model_name = self._provider_meta()

        existing_assessment = self.repo.get_assessment_by_request(request.request_id)
        if existing_assessment is not None:
            existing_teaching = self.repo.get_teaching_by_request(request.request_id)
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="duplicate",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                assessment=AssessmentOutput.model_validate(existing_assessment.payload_json),
                teaching=(
                    TeachingOutput.model_validate(existing_teaching.payload_json)
                    if existing_teaching is not None
                    else None
                ),
                warnings=[f"Request {request.request_id} was already processed."],
            )

        drawing = self.repo.get_drawing(request.drawing_id)
        if drawing is None:
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="drawing_not_found",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                warnings=[f"Drawing {request.drawing_id} not found."],
            )

        student = self.repo.get_student(request.student_id)
        if student is None:
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="student_not_found",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                warnings=[f"Student {request.student_id} not found."],
            )

        if drawing.student_id != request.student_id:
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="drawing_not_found",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                warnings=[f"Drawing {request.drawing_id} does not belong to student {request.student_id}."],
            )

        lesson_id = request.lesson_id or drawing.lesson_id
        attempt_number = drawing.attempt_number or 1
        previous_skill_scores = self.repo.latest_skill_scores(student.id)
        skill_history = self.repo.skill_score_history(student.id)
        repeated_difficulty_skills = self.repo.detect_repeated_difficulty_skills(student.id)

        diagnosis_mode: Literal["initial_diagnostic", "ongoing", "step_check"] = (
            "initial_diagnostic"
            if request.diagnosis_mode == "initial_diagnostic" or not skill_history
            else ("step_check" if request.diagnosis_mode == "step_check" else "ongoing")
        )

        context = AgentContext(
            request_id=request.request_id,
            trace_id=trace_id,
            student_id=student.id,
            session_id=f"session_{uuid.uuid4().hex}",
        )

        assessment_input = AssessmentInput(
            drawing=ImageReference(
                image_id=drawing.id,
                storage_url=drawing.image_path,
                mime_type=drawing.mime_type,
            ),
            task_description=request.task_description or drawing.task_description or "Drawing practice",
            student_intent=request.student_intent if request.student_intent is not None else drawing.student_intent,
            light_source_position=request.light_source_position,
            medium=drawing.medium or "pencil",
            requested_categories=request.requested_categories,
            student=StudentSnapshot(
                experience_level=_normalize_level(student.experience_level),
                preferred_medium=drawing.medium,
                previous_skill_scores=previous_skill_scores,
                previous_skill_history=skill_history,
            ),
            image_quality_hint=request.image_quality_hint,
            lesson_id=lesson_id,
            attempt_number=attempt_number,
            diagnosis_mode=diagnosis_mode,
            image_local_path=drawing.image_path,
        )

        # CRITICAL TRANSPARENCY RULE: Never silently fall back to MockModelProvider on real provider failure!
        try:
            assessment_result = await self.assessment_agent.execute(
                AgentRequest(context=context, payload=assessment_input)
            )
        except Exception as exc:
            logger.exception("AssessmentAgent provider failure (no silent mock fallback): %s", exc)
            err_msg = f"קריאת המודל ({provider_mode}) נכשלה במהלך האבחון: {exc}"
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="provider_failed",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                provider_error=err_msg,
                assessment=None,
                teaching=None,
                warnings=["provider_call_failed", f"provider={provider_mode}"],
            )

        assessment_output = assessment_result.payload
        if assessment_output is None:
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="assessment_failed",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                warnings=assessment_result.warnings,
            )

        assessment_record = self.repo.save_assessment(
            request_id=request.request_id,
            drawing_id=drawing.id,
            output=assessment_output,
            confidence=assessment_result.confidence,
        )

        # Only persist skill observations when image was readable and clarification wasn't required
        if not assessment_output.requires_clarification and assessment_output.skill_assessments:
            self.repo.save_skill_observations(
                student_id=student.id,
                drawing_id=drawing.id,
                assessments=assessment_output.skill_assessments,
            )

        # Evaluate deterministic rule-based pedagogical decision
        decision = self.decision_engine.decide(
            assessment=assessment_output,
            skill_history=skill_history,
            attempt_number=attempt_number,
            repeated_difficulty_skills=repeated_difficulty_skills,
            student_experience_level=student.experience_level,
        )
        self.repo.save_student_decision(
            student_id=student.id,
            drawing_id=drawing.id,
            lesson_id=lesson_id,
            decision=decision.to_dict(),
        )

        if request.practice_duration_seconds and request.practice_duration_seconds > 0:
            self.repo.save_practice_log(
                student_id=student.id,
                drawing_id=drawing.id,
                skill_id=decision.target_skill_id,
                difficulty_level=_level_to_difficulty(student.experience_level),
                duration_seconds=request.practice_duration_seconds,
                coaching_level=0,
                notes=request.task_description or drawing.task_description,
            )

        if assessment_result.status == "clarification_required":
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="clarification_required",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                assessment=assessment_output,
                teaching=None,
                decision=decision.to_dict(),
                clarification_question=assessment_output.clarification_question,
                warnings=assessment_result.warnings,
            )

        teaching_input = TeachingInput(
            assessment=assessment_output,
            preferences=TeachingPreferences(
                max_feedback_points=2,
                detail_level=_normalize_detail_level(student.preferred_feedback_length),
                tone=_normalize_tone(student.preferred_tone),
                response_language=_normalize_language(request.response_language),
                student_level=_normalize_level(student.experience_level),
            ),
            lesson_id=lesson_id,
            attempt_number=attempt_number,
            repeated_difficulty_skills=repeated_difficulty_skills,
            decision_context=decision.to_dict(),
        )

        # CRITICAL TRANSPARENCY RULE: Never silently fall back to MockModelProvider on real provider failure!
        try:
            teaching_result = await self.teaching_agent.execute(
                AgentRequest(context=context, payload=teaching_input)
            )
        except Exception as exc:
            logger.exception("TeachingAgent provider failure (no silent mock fallback): %s", exc)
            err_msg = f"קריאת המודל ({provider_mode}) נכשלה במהלך יצירת ההוראה: {exc}"
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="provider_failed",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                provider_error=err_msg,
                assessment=assessment_output,
                teaching=None,
                decision=decision.to_dict(),
                warnings=[*assessment_result.warnings, "provider_call_failed", f"provider={provider_mode}"],
            )

        warnings = [*assessment_result.warnings, *teaching_result.warnings]
        if teaching_result.status != "success" or teaching_result.payload is None:
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="teaching_validation_failed",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                assessment=assessment_output,
                teaching=None,
                decision=decision.to_dict(),
                warnings=warnings,
            )

        # Validate teaching against assessment even if a custom/test TeachingAgent bypassed internal validation
        from drawmentor.agents.teaching import validate_teaching_against_assessment

        post_validation_warnings = validate_teaching_against_assessment(
            teaching_result.payload,
            assessment_output,
        )
        if post_validation_warnings:
            warnings.extend(post_validation_warnings)
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="teaching_validation_failed",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                assessment=assessment_output,
                teaching=None,
                decision=decision.to_dict(),
                warnings=warnings,
            )

        quality_warnings = validate_feedback_quality(teaching_result.payload, request.light_source_position)
        if quality_warnings:
            warnings.extend(quality_warnings)
            return FeedbackResponse(
                request_id=request.request_id,
                trace_id=trace_id,
                status="feedback_quality_failed",
                model_provider=provider_mode,
                is_mock=is_mock,
                model_name=model_name,
                assessment=assessment_output,
                teaching=None,
                decision=decision.to_dict(),
                warnings=warnings,
            )

        svg_demo = teaching_result.payload.svg_demonstration or build_skill_demonstration(
            decision.target_skill_id,
            light_source_position=request.light_source_position,
            findings=assessment_output.improvement_findings,
        )
        teaching_result.payload.svg_demonstration = svg_demo

        self.repo.save_teaching_feedback(
            request_id=request.request_id,
            assessment_id=assessment_record.id,
            output=teaching_result.payload,
            confidence=teaching_result.confidence,
        )

        # Update lesson progress automatically if linked to a curriculum lesson
        if lesson_id:
            lesson_info = get_lesson(lesson_id)
            avg_score = (
                sum(s.score for s in assessment_output.skill_assessments) / len(assessment_output.skill_assessments)
                if assessment_output.skill_assessments
                else 0.5
            )
            rubric_level = score_to_rubric_level(avg_score)
            self.repo.upsert_lesson_progress(
                student_id=student.id,
                lesson_id=lesson_id,
                week_number=lesson_info["week_number"] if lesson_info else student.current_week,
                day_number=lesson_info["day_number"] if lesson_info else 1,
                status="completed" if decision.action == "advance" else "in_progress",
                current_stage="decision",
                increment_attempts=True,
                rubric_level=rubric_level,
                teacher_decision=decision.action,
            )

        return FeedbackResponse(
            request_id=request.request_id,
            trace_id=trace_id,
            status="success",
            model_provider=provider_mode,
            is_mock=is_mock,
            model_name=model_name,
            assessment=assessment_output,
            teaching=teaching_result.payload,
            decision=decision.to_dict(),
            svg_demonstration=svg_demo,
            warnings=warnings,
        )


def _normalize_level(value: str) -> Literal["beginner", "intermediate", "advanced", "unknown"]:
    if value in ("beginner", "intermediate", "advanced", "unknown"):
        return value
    return "unknown"


def _level_to_difficulty(value: str) -> int:
    return {"beginner": 1, "intermediate": 2, "advanced": 3}.get(value, 1)


def _normalize_detail_level(value: str) -> Literal["brief", "normal", "detailed"]:
    if value in ("brief", "normal", "detailed"):
        return value
    return "brief"


def _normalize_tone(value: str) -> Literal["encouraging", "direct", "gentle"]:
    if value in ("encouraging", "direct", "gentle"):
        return value
    return "encouraging"


def _normalize_language(value: str) -> Literal["hebrew", "english"]:
    if value in ("hebrew", "english"):
        return value
    return "hebrew"
