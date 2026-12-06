from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.coaching.media_gate import MediaGate
from drawmentor.coaching.pedagogical_controller import PedagogicalController
from drawmentor.config import get_settings
from drawmentor.contracts import AgentContext, AgentRequest
from drawmentor.db import models
from drawmentor.knowledge_base import list_common_mistakes, list_exercises, list_techniques
from drawmentor.repositories import DrawMentorRepository
from drawmentor.schemas.assessment import AssessmentInput, ImageReference, StudentSnapshot
from drawmentor.schemas.teaching import TeachingInput, TeachingPreferences
from drawmentor.skill_graph import get_skill, normalize_skill_id
from drawmentor.state_store import SessionFrameStore, get_frame_store
from drawmentor.svg_demos import build_skill_demonstration

logger = logging.getLogger(__name__)

# Measured/configured latency targets & cost estimates
LATENCY_TARGET_FRAME_MS = 3500.0
LATENCY_TARGET_VOICE_QA_MS = 1500.0
ESTIMATED_VISION_CALL_USD = 0.0025
ESTIMATED_TEXT_CALL_USD = 0.0006


class LiveTutorAnswerOutput(BaseModel):
    answer_he: str
    show_demo: bool = False
    demo_skill_id: str | None = None
    next_check_he: str | None = None


LIVE_VOICE_QA_SYSTEM_PROMPT = """
You are DrawMentor, a live interactive personal drawing tutor speaking aloud to a student during a drawing session.
Answer concisely in natural spoken Hebrew (2-4 short sentences max so it sounds clear over TTS).
Strictly ground your answer in:
- The active step goal
- The latest verified visual findings from the student's drawing (never invent unseen defects)
- The student's pending fix (if any) and recent conversation history
Explain HOW to adjust and WHY, and offer to verify on camera once they try the fix.
Set show_demo=true if a geometric SVG visual demonstration will clarify the answer.
Return ONLY JSON matching LiveTutorAnswerOutput.
""".strip()


def _build_default_steps(skill_id: str, exercise_id: str | None = None) -> list[dict[str, Any]]:
    canon = normalize_skill_id(skill_id)
    exercises = list_exercises(skill_id=canon)
    chosen = next((e for e in exercises if e["exercise_id"] == exercise_id), None) or (exercises[0] if exercises else None)
    if chosen and chosen.get("steps_he"):
        steps = []
        for idx, text in enumerate(chosen["steps_he"]):
            steps.append(
                {
                    "step_index": idx,
                    "title_he": f"שלב {idx + 1}",
                    "goal_he": text,
                    "status": "active" if idx == 0 else "pending",
                    "revisions": [],
                    "skip_reason": None,
                }
            )
        return steps
    return [
        {
            "step_index": 0,
            "title_he": "שלב 1 — שלד וקווי בנייה",
            "goal_he": "שרטט קווי בנייה בהירים בלבד (ציר / מסגרת / קו אופק) לפני פרטים.",
            "status": "active",
            "revisions": [],
            "skip_reason": None,
        },
        {
            "step_index": 1,
            "title_he": "שלב 2 — בניית צורה ופרופורציה",
            "goal_he": "מקם את הצורות המרכזיות ובדוק יחסי גובה-רוחב או התכנסות עומק.",
            "status": "pending",
            "revisions": [],
            "skip_reason": None,
        },
        {
            "step_index": 2,
            "title_he": "שלב 3 — בדיקה והדגשה סופית",
            "goal_he": "השווה מול הדגמת התיקון והדגש קו סופי נקי וערכי אור-צל.",
            "status": "pending",
            "revisions": [],
            "skip_reason": None,
        },
    ]


class CoachingSessionManager:
    """Manages all 3 mandatory real-time coaching levels with persisted DB state."""

    def __init__(
        self,
        *,
        db: Session,
        assessment_agent: AssessmentAgent,
        teaching_agent: TeachingAgent,
        media_gate: MediaGate | None = None,
        controller: PedagogicalController | None = None,
        frame_store: SessionFrameStore | None = None,
    ) -> None:
        self.db = db
        self.repo = DrawMentorRepository(db)
        self.assessment_agent = assessment_agent
        self.teaching_agent = teaching_agent
        self.media_gate = media_gate or MediaGate()
        self.controller = controller or PedagogicalController()
        self.frame_store = frame_store or get_frame_store()

    def _provider_meta(self) -> dict[str, Any]:
        provider = getattr(self.assessment_agent, "provider", None)
        is_mock = bool(getattr(provider, "is_mock", False))
        return {
            "model_provider": "mock" if is_mock else "openai",
            "is_mock": is_mock,
            "model_name": "mock-deterministic" if is_mock else getattr(provider, "model", get_settings().openai_model),
        }

    def create_session(
        self,
        *,
        student_id: str,
        level: int,
        skill_id: str = "perspective.one_point",
        exercise_id: str | None = None,
        media_consent_granted: bool = False,
        interval_seconds: int = 5,
        feedback_frequency: str = "medium",
        light_source_position: str | None = None,
    ) -> dict[str, Any]:
        if level not in (1, 2, 3):
            raise ValueError("Coaching level must be 1, 2, or 3.")

        student = self.repo.get_student(student_id)
        if student is None:
            raise KeyError(f"Student {student_id} not found.")

        canon_skill = normalize_skill_id(skill_id)
        steps = _build_default_steps(canon_skill, exercise_id)
        level_disclaimer = {
            1: "רמה 1: תרגול מודרך שלב-אחר-שלב עם צילום/העלאה לפי דרישה.",
            2: "רמה 2: ניטור צילומים תקופתי אוטומטי מהמצלמה (אינו וידאו רציף בזמן אמת).",
            3: "רמה 3: מורה חי אינטראקטיבי במצלמה + קול (STT/TTS עם התערבות קצרה ו-Barge-in).",
        }[level]

        state_json = {
            "light_source_position": light_source_position,
            "last_fingerprint": None,
            "previous_finding_keys": [],
            "latest_findings_summary": [],
            "pending_fix_category": None,
            "started_at_ts": time.time(),
            "last_utterance_he": f"מתחילים תרגול ברמה {level} במיומנות {self._skill_name(canon_skill)}. {steps[0]['goal_he']}",
            "camera_active": level in (2, 3) and media_consent_granted,
            "mic_active": level == 3 and media_consent_granted,
            "monitoring_mode": (
                "step_by_step_on_demand"
                if level == 1
                else ("periodic_snapshots_not_continuous_video" if level == 2 else "interactive_camera_and_voice")
            ),
            "disclaimer_he": level_disclaimer,
            "latency_target_ms": LATENCY_TARGET_FRAME_MS,
            "voice_latency_target_ms": LATENCY_TARGET_VOICE_QA_MS,
            "conversation_history": [],
            "barge_in_count": 0,
            "fallback_recommended_level": None,
        }

        session = models.CoachingSession(
            id=f"coach_{uuid4().hex[:12]}",
            student_id=student_id,
            level=level,
            skill_id=canon_skill,
            exercise_id=exercise_id or f"drill_{canon_skill}",
            status="active",
            media_consent_granted=bool(media_consent_granted),
            interval_seconds=max(2, min(60, int(interval_seconds))),
            feedback_frequency=feedback_frequency if feedback_frequency in ("low", "medium", "high") else "medium",
            is_muted=False,
            current_step_index=0,
            steps_json=steps,
            state_json=state_json,
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)

        self._record_event(
            session_id=session.id,
            event_type="session_started",
            step_index=0,
            payload={"level": level, "skill_id": canon_skill, "consent": media_consent_granted},
        )
        return self.serialize_session(session)

    def get_session(self, session_id: str) -> models.CoachingSession:
        session = self.db.get(models.CoachingSession, session_id)
        if session is None:
            raise KeyError(f"Coaching session {session_id} not found.")
        return session

    def list_sessions(self, student_id: str) -> list[dict[str, Any]]:
        rows = (
            self.db.execute(
                select(models.CoachingSession)
                .where(models.CoachingSession.student_id == student_id)
                .order_by(models.CoachingSession.created_at.desc())
                .limit(20)
            )
            .scalars()
            .all()
        )
        return [self.serialize_session(r) for r in rows]

    def serialize_session(self, session: models.CoachingSession) -> dict[str, Any]:
        steps = list(session.steps_json or [])
        idx = min(session.current_step_index, max(0, len(steps) - 1))
        current_step = steps[idx] if steps else None
        demo = build_skill_demonstration(
            session.skill_id,
            light_source_position=(session.state_json or {}).get("light_source_position"),
        )
        return {
            "session_id": session.id,
            "student_id": session.student_id,
            "level": session.level,
            "skill_id": session.skill_id,
            "skill_name_he": self._skill_name(session.skill_id),
            "exercise_id": session.exercise_id,
            "status": session.status,
            "media_consent_granted": session.media_consent_granted,
            "interval_seconds": session.interval_seconds,
            "feedback_frequency": session.feedback_frequency,
            "is_muted": session.is_muted,
            "current_step_index": session.current_step_index,
            "current_step": current_step,
            "steps": steps,
            "state": dict(session.state_json or {}),
            "telemetry": {
                "total_frames_received": session.total_frames_received,
                "total_frames_analyzed": session.total_frames_analyzed,
                "total_interventions": session.total_interventions,
                "estimated_cost_usd": round(session.estimated_cost_usd, 5),
                "avg_latency_ms": round(session.avg_latency_ms, 1),
                "latency_target_ms": LATENCY_TARGET_FRAME_MS,
            },
            "demo": demo,
            **self._provider_meta(),
            "created_at": session.created_at.isoformat() if session.created_at else None,
            "updated_at": session.updated_at.isoformat() if session.updated_at else None,
        }

    # --- Controls (all levels) ---
    def update_controls(
        self,
        session_id: str,
        *,
        status: str | None = None,
        media_consent_granted: bool | None = None,
        interval_seconds: int | None = None,
        feedback_frequency: str | None = None,
        is_muted: bool | None = None,
        camera_active: bool | None = None,
        mic_active: bool | None = None,
        barge_in: bool = False,
    ) -> dict[str, Any]:
        session = self.get_session(session_id)
        state = dict(session.state_json or {})
        if status in ("active", "paused", "completed", "fallback"):
            prev_status = session.status
            session.status = status
            if status in ("paused", "completed"):
                state["camera_active"] = False
                state["mic_active"] = False
            if status == "completed" and prev_status != "completed":
                started_ts = float(state.get("started_at_ts") or time.time())
                elapsed_sec = max(15, int(time.time() - started_ts))
                self.repo.save_practice_log(
                    student_id=session.student_id,
                    drawing_id=None,
                    skill_id=session.skill_id,
                    difficulty_level=2 if session.level >= 2 else 1,
                    duration_seconds=elapsed_sec,
                    coaching_level=session.level,
                    notes=f"Coaching Level {session.level} session {session.id}",
                )
        if media_consent_granted is not None:
            session.media_consent_granted = bool(media_consent_granted)
            if not media_consent_granted:
                state["camera_active"] = False
                state["mic_active"] = False
                self.frame_store.clear(session.id)
        if interval_seconds is not None:
            session.interval_seconds = max(2, min(60, int(interval_seconds)))
        if feedback_frequency in ("low", "medium", "high"):
            session.feedback_frequency = feedback_frequency
        if is_muted is not None:
            session.is_muted = bool(is_muted)
        if camera_active is not None:
            state["camera_active"] = bool(camera_active) and session.media_consent_granted
        if mic_active is not None:
            state["mic_active"] = bool(mic_active) and session.media_consent_granted
        if barge_in:
            state["barge_in_count"] = int(state.get("barge_in_count", 0)) + 1
            self._record_event(
                session_id=session.id,
                event_type="barge_in",
                step_index=session.current_step_index,
                payload={"interrupted_utterance": state.get("last_utterance_he")},
            )
        session.state_json = state
        self.db.commit()
        self.db.refresh(session)
        return self.serialize_session(session)

    def repeat_last(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        state = dict(session.state_json or {})
        utterance = state.get("last_utterance_he") or "אין עדיין הנחיה קודמת לחזרה."
        self._record_event(
            session_id=session.id,
            event_type="repeat_requested",
            step_index=session.current_step_index,
            payload={"utterance_he": utterance},
        )
        return {
            "session_id": session.id,
            "is_muted": session.is_muted,
            "utterance_he": utterance,
            "speech_text_he": None if session.is_muted else utterance,
        }

    def conscious_skip_step(self, session_id: str, *, reason: str = "דילוג מודע של התלמיד") -> dict[str, Any]:
        session = self.get_session(session_id)
        steps = [dict(s) for s in (session.steps_json or [])]
        if not steps:
            return self.serialize_session(session)
        idx = min(session.current_step_index, len(steps) - 1)
        steps[idx]["status"] = "skipped"
        steps[idx]["skip_reason"] = reason
        if idx + 1 < len(steps):
            session.current_step_index = idx + 1
            steps[idx + 1]["status"] = "active"
        else:
            session.status = "completed"
        session.steps_json = steps
        self.db.commit()
        self.db.refresh(session)
        self._record_event(
            session_id=session.id,
            event_type="step_skipped",
            step_index=idx,
            payload={"reason": reason, "next_step_index": session.current_step_index},
        )
        return self.serialize_session(session)

    # --- LEVEL 1: Step-by-Step Guided Practice & On-Demand Capture ---
    async def submit_step_capture(
        self,
        *,
        session_id: str,
        image_bytes: bytes,
        image_path: str | None = None,
        mime_type: str = "image/png",
        student_note: str | None = None,
        image_quality_hint: str | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        session = self.get_session(session_id)
        student = self.repo.get_student(session.student_id)
        steps = [dict(s) for s in (session.steps_json or [])]
        idx = min(session.current_step_index, max(0, len(steps) - 1))
        current_step = steps[idx]
        step_goal = current_step["goal_he"]
        revision_num = len(current_step.get("revisions", [])) + 1
        meta = self._provider_meta()

        # Run AssessmentAgent strictly against current step goal
        context = AgentContext(
            request_id=f"l1_{session.id}_s{idx}_r{revision_num}_{uuid4().hex[:6]}",
            trace_id=f"trace_{uuid4().hex}",
            student_id=session.student_id,
            session_id=session.id,
        )
        assessment_input = AssessmentInput(
            drawing=ImageReference(
                image_id=f"step_{session.id}_{idx}_{revision_num}",
                storage_url=image_path or f"/memory/{session.id}_{idx}_{revision_num}.png",
                mime_type=mime_type,
            ),
            task_description=f"{self._skill_name(session.skill_id)} — {step_goal}",
            student_intent=student_note or step_goal,
            light_source_position=(session.state_json or {}).get("light_source_position"),
            medium="pencil",
            requested_categories=[session.skill_id],
            student=StudentSnapshot(
                experience_level=student.experience_level if student else "beginner",  # type: ignore[arg-type]
                previous_skill_scores=self.repo.latest_skill_scores(session.student_id),
                previous_skill_history=self.repo.skill_score_history(session.student_id),
            ),
            image_quality_hint=image_quality_hint,
            attempt_number=revision_num,
            diagnosis_mode="step_check",
            step_goal=step_goal,
            image_local_path=image_path,
        )

        # Also run deterministic quality check directly on image_bytes when image_path wasn't saved
        if not image_path:
            gate = self.media_gate.evaluate_frame(
                image_bytes=image_bytes,
                media_consent_granted=True,  # Level 1 explicit user upload/capture
                session_status="active",
                previous_fingerprint=None,
                previous_bytes=None,
                seconds_since_last_analysis=None,
                image_quality_hint=image_quality_hint,
                force_analyze=True,
            )
            if not gate.should_analyze:
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                return {
                    "status": "clarification_required",
                    "session_id": session.id,
                    "step_index": idx,
                    "revision_number": revision_num,
                    "clarification_question": gate.user_notice_he,
                    "image_quality_status": gate.quality.status,
                    "latency_ms": latency_ms,
                    **meta,
                }

        try:
            assessment_res = await self.assessment_agent.execute(
                AgentRequest(context=context, payload=assessment_input)
            )
        except Exception as exc:
            logger.exception("Level 1 AssessmentAgent failed (explicit error, no mock fallback): %s", exc)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "status": "provider_failed",
                "session_id": session.id,
                "step_index": idx,
                "provider_error": f"קריאת המודל ({meta['model_provider']}) נכשלה בבדיקת השלב: {exc}",
                "latency_ms": latency_ms,
                **meta,
            }

        assessment_out = assessment_res.payload
        if assessment_out is None or assessment_out.requires_clarification:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "status": "clarification_required",
                "session_id": session.id,
                "step_index": idx,
                "revision_number": revision_num,
                "assessment": assessment_out.model_dump(mode="json") if assessment_out else None,
                "clarification_question": assessment_out.clarification_question if assessment_out else "נדרש צילום ברור יותר.",
                "latency_ms": latency_ms,
                **meta,
            }

        teaching_input = TeachingInput(
            assessment=assessment_out,
            preferences=TeachingPreferences(
                max_feedback_points=1,
                detail_level="brief",
                tone="encouraging",
                response_language="hebrew",
                student_level=student.experience_level if student else "beginner",  # type: ignore[arg-type]
            ),
            attempt_number=revision_num,
        )
        try:
            teaching_res = await self.teaching_agent.execute(
                AgentRequest(context=context, payload=teaching_input)
            )
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "status": "provider_failed",
                "session_id": session.id,
                "step_index": idx,
                "assessment": assessment_out.model_dump(mode="json"),
                "provider_error": f"קריאת המודל ({meta['model_provider']}) נכשלה בהפקת הנחיית שלב: {exc}",
                "latency_ms": latency_ms,
                **meta,
            }

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        avg_score = (
            sum(s.score for s in assessment_out.skill_assessments) / len(assessment_out.skill_assessments)
            if assessment_out.skill_assessments
            else 0.55
        )
        step_passed = avg_score >= 0.70 or revision_num >= 2 and avg_score >= 0.65

        revision_entry = {
            "revision": revision_num,
            "score": round(avg_score, 3),
            "passed": step_passed,
            "primary_feedback": teaching_res.payload.primary_improvement.explanation if teaching_res.payload else "",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        current_step.setdefault("revisions", []).append(revision_entry)

        advanced = False
        if step_passed:
            current_step["status"] = "completed"
            if idx + 1 < len(steps):
                session.current_step_index = idx + 1
                steps[idx + 1]["status"] = "active"
                advanced = True
            else:
                session.status = "completed"
        else:
            current_step["status"] = "needs_revision"

        session.steps_json = steps
        session.total_frames_received += 1
        session.total_frames_analyzed += 1
        session.total_interventions += 1
        if not meta["is_mock"]:
            session.estimated_cost_usd += ESTIMATED_VISION_CALL_USD + ESTIMATED_TEXT_CALL_USD
        self._update_avg_latency(session, latency_ms)

        state = dict(session.state_json or {})
        if teaching_res.payload:
            state["last_utterance_he"] = teaching_res.payload.primary_improvement.explanation
        session.state_json = state
        self.db.commit()
        self.db.refresh(session)

        self._record_event(
            session_id=session.id,
            event_type="step_capture_evaluated",
            step_index=idx,
            intervened=True,
            latency_ms=latency_ms,
            payload={"revision": revision_num, "score": avg_score, "step_passed": step_passed, "advanced": advanced},
        )

        demo = build_skill_demonstration(
            session.skill_id,
            light_source_position=state.get("light_source_position"),
            findings=assessment_out.improvement_findings,
        )
        return {
            "status": "success",
            "session_id": session.id,
            "step_index": idx,
            "revision_number": revision_num,
            "step_passed": step_passed,
            "advanced_to_next_step": advanced,
            "next_step_index": session.current_step_index,
            "assessment": assessment_out.model_dump(mode="json"),
            "teaching": teaching_res.payload.model_dump(mode="json") if teaching_res.payload else None,
            "svg_demonstration": demo,
            "latency_ms": latency_ms,
            "session": self.serialize_session(session),
            **meta,
        }

    # --- LEVEL 2 & LEVEL 3: Periodic Snapshot Monitoring / Live Camera Frame ---
    async def process_camera_frame(
        self,
        *,
        session_id: str,
        image_bytes: bytes,
        image_path: str | None = None,
        mime_type: str = "image/png",
        image_quality_hint: str | None = None,
        client_metrics: dict[str, Any] | None = None,
        student_activity_state: str = "drawing",
        bypass_cooldown: bool = False,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        session = self.get_session(session_id)
        state = dict(session.state_json or {})
        meta = self._provider_meta()
        session.total_frames_received += 1

        now_ts = time.time()
        last_ts = self.frame_store.get_last_analysis_ts(session.id)
        seconds_since = None if (bypass_cooldown or last_ts is None) else max(0.0, now_ts - last_ts)

        gate = self.media_gate.evaluate_frame(
            image_bytes=image_bytes,
            media_consent_granted=session.media_consent_granted,
            session_status=session.status,
            previous_fingerprint=state.get("last_fingerprint"),
            previous_bytes=self.frame_store.get_last_frame(session.id),
            seconds_since_last_analysis=seconds_since,
            feedback_frequency=session.feedback_frequency,
            image_quality_hint=image_quality_hint,
            client_metrics=client_metrics,
        )

        if not gate.should_analyze:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            self.db.commit()
            self._record_event(
                session_id=session.id,
                event_type="frame_suppressed",
                step_index=session.current_step_index,
                frame_fingerprint=gate.frame_fingerprint,
                change_score=gate.change_score,
                intervened=False,
                suppression_reason=gate.suppression_reason,
                latency_ms=latency_ms,
                payload={"notice_he": gate.user_notice_he, "quality_status": gate.quality.status},
            )
            return {
                "status": "suppressed",
                "session_id": session.id,
                "level": session.level,
                "analyzed": False,
                "intervened": False,
                "suppression_reason": gate.suppression_reason,
                "change_score": gate.change_score,
                "image_quality_status": gate.quality.status,
                "user_notice_he": gate.user_notice_he,
                "latency_ms": latency_ms,
                "monitoring_mode": state.get("monitoring_mode"),
                **meta,
            }

        # Frame passed MediaGate -> run AssessmentAgent
        steps = list(session.steps_json or [])
        idx = min(session.current_step_index, max(0, len(steps) - 1))
        step_goal = steps[idx]["goal_he"] if steps else "בדיקת התקדמות הציור"
        student = self.repo.get_student(session.student_id)

        context = AgentContext(
            request_id=f"live_{session.id}_{session.total_frames_received}_{uuid4().hex[:6]}",
            trace_id=f"trace_{uuid4().hex}",
            student_id=session.student_id,
            session_id=session.id,
        )
        assessment_input = AssessmentInput(
            drawing=ImageReference(
                image_id=f"frame_{session.id}_{session.total_frames_received}",
                storage_url=image_path or f"/memory/{gate.frame_fingerprint}.png",
                mime_type=mime_type,
            ),
            task_description=f"{self._skill_name(session.skill_id)} — {step_goal}",
            student_intent=step_goal,
            light_source_position=state.get("light_source_position"),
            medium="pencil",
            requested_categories=[session.skill_id],
            student=StudentSnapshot(
                experience_level=student.experience_level if student else "beginner",  # type: ignore[arg-type]
                previous_skill_scores=self.repo.latest_skill_scores(session.student_id),
                previous_skill_history=self.repo.skill_score_history(session.student_id),
            ),
            image_quality_hint=image_quality_hint,
            attempt_number=max(1, session.total_frames_analyzed + 1),
            diagnosis_mode="step_check",
            step_goal=step_goal,
            previous_findings_summary=list(state.get("latest_findings_summary", [])),
            image_local_path=image_path,
        )

        try:
            assessment_res = await self.assessment_agent.execute(
                AgentRequest(context=context, payload=assessment_input)
            )
        except Exception as exc:
            logger.exception("Live coaching provider failure (offering Level 1/2 fallback): %s", exc)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            fallback_target = 1 if session.level == 2 else 2
            state["fallback_recommended_level"] = fallback_target
            session.state_json = state
            self.db.commit()
            return {
                "status": "provider_failed",
                "session_id": session.id,
                "level": session.level,
                "analyzed": False,
                "intervened": False,
                "provider_error": f"חיבור המודל ({meta['model_provider']}) נכשל במהלך הניטור החי: {exc}",
                "fallback_options": [
                    {"level": 1, "label_he": "מעבר לרמה 1 — צילום ובדיקה לפי דרישה (מומלץ בחיבור לא יציב)"},
                    {"level": 2, "label_he": "מעבר לרמה 2 — ניטור צילומים תקופתי"},
                ],
                "recommended_fallback_level": fallback_target,
                "latency_ms": latency_ms,
                **meta,
            }

        assessment_out = assessment_res.payload
        assert assessment_out is not None
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        # Pedagogical intervention controller (knows when NOT to intervene!)
        intervention = self.controller.decide_intervention(
            assessment=assessment_out,
            step_goal=step_goal,
            target_skill_id=session.skill_id,
            previous_finding_keys=list(state.get("previous_finding_keys", [])),
            pending_fix_category=state.get("pending_fix_category"),
            feedback_frequency=session.feedback_frequency,
            is_muted=session.is_muted,
            student_activity_state=student_activity_state,
        )

        # Update session memory & telemetry (via shared multi-worker FrameStore)
        self.frame_store.set_last_frame(session.id, image_bytes)
        self.frame_store.set_last_analysis_ts(session.id, now_ts)
        state["last_fingerprint"] = gate.frame_fingerprint
        state["latest_findings_summary"] = [
            f"[{f.category}/{f.severity}] {f.observation}"
            for f in assessment_out.improvement_findings[:3]
        ]
        session.total_frames_analyzed += 1
        if not meta["is_mock"]:
            session.estimated_cost_usd += ESTIMATED_VISION_CALL_USD
        self._update_avg_latency(session, latency_ms)

        if intervention.intervene:
            session.total_interventions += 1
            if intervention.short_message_he:
                state["last_utterance_he"] = intervention.short_message_he
            fk = intervention.details.get("finding_key")
            if fk:
                keys = list(state.get("previous_finding_keys", []))
                keys.append(fk)
                state["previous_finding_keys"] = keys[-10:]
            if intervention.intervention_type == "proactive_correction":
                state["pending_fix_category"] = intervention.demo_skill_id or session.skill_id
            elif intervention.fix_verified:
                state["pending_fix_category"] = None

        session.state_json = state
        self.db.commit()
        self.db.refresh(session)

        self._record_event(
            session_id=session.id,
            event_type="frame_analyzed",
            step_index=session.current_step_index,
            frame_fingerprint=gate.frame_fingerprint,
            change_score=gate.change_score,
            intervened=intervention.intervene,
            suppression_reason=None if intervention.intervene else intervention.reason,
            latency_ms=latency_ms,
            payload=intervention.to_dict(),
        )

        demo = (
            build_skill_demonstration(
                intervention.demo_skill_id or session.skill_id,
                light_source_position=state.get("light_source_position"),
                findings=assessment_out.improvement_findings,
            )
            if intervention.show_demo
            else None
        )

        return {
            "status": "success",
            "session_id": session.id,
            "level": session.level,
            "analyzed": True,
            "intervened": intervention.intervene,
            "intervention": intervention.to_dict(),
            "change_score": gate.change_score,
            "image_quality_status": assessment_out.image_quality_status,
            "assessment": assessment_out.model_dump(mode="json"),
            "svg_demonstration": demo,
            "speech_text_he": intervention.speech_text_he,
            "allow_barge_in": True,
            "latency_ms": latency_ms,
            "within_latency_target": latency_ms <= LATENCY_TARGET_FRAME_MS,
            "telemetry": {
                "total_frames_received": session.total_frames_received,
                "total_frames_analyzed": session.total_frames_analyzed,
                "total_interventions": session.total_interventions,
                "estimated_cost_usd": round(session.estimated_cost_usd, 5),
                "avg_latency_ms": round(session.avg_latency_ms, 1),
            },
            "monitoring_mode": state.get("monitoring_mode"),
            **meta,
        }

    # --- LEVEL 1 & LEVEL 3: Contextual Tutor Question (Voice or Text) ---
    async def answer_student_question(
        self,
        *,
        session_id: str,
        question_text: str,
        input_mode: str = "voice",
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        session = self.get_session(session_id)
        state = dict(session.state_json or {})
        meta = self._provider_meta()
        steps = list(session.steps_json or [])
        idx = min(session.current_step_index, max(0, len(steps) - 1))
        step_goal = steps[idx]["goal_he"] if steps else ""

        q_clean = (question_text or "").strip()
        if not q_clean:
            raise ValueError("Question text cannot be empty.")

        # Check voice commands embedded in natural Hebrew/English speech
        q_lower = q_clean.lower()
        if any(cmd in q_lower for cmd in ("חזור", "שוב", "תגיד שוב", "repeat")):
            rep = self.repeat_last(session_id)
            return {
                "status": "success",
                "command_handled": "repeat",
                "answer_he": rep["utterance_he"],
                "speech_text_he": rep["speech_text_he"],
                "allow_barge_in": True,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                **meta,
            }
        if any(cmd in q_lower for cmd in ("השתק", "שקט", "mute")):
            self.update_controls(session_id, is_muted=True)
            return {
                "status": "success",
                "command_handled": "mute",
                "answer_he": "השתקתי את ההנחיות הקוליות. תוכל להמשיך לראות משוב כתוב והדגמות.",
                "speech_text_he": None,
                "is_muted": True,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                **meta,
            }

        # Build context-grounded answer: real LLM when provider is OpenAI, deterministic KB when Mock
        skill_name = self._skill_name(session.skill_id)
        wants_demo = any(w in q_lower for w in ("הדגמ", "תראה", "דוגמ", "קו עזר", "מגוז", "אור", "demo", "show"))
        latest_findings = list(state.get("latest_findings_summary", []))
        conv = list(state.get("conversation_history", []))
        demo_skill_id = session.skill_id

        provider = getattr(self.teaching_agent, "provider", None)
        if provider is not None and not getattr(provider, "is_mock", True):
            user_prompt = (
                f"Skill: {skill_name} ({session.skill_id})\n"
                f"Active step goal: {step_goal}\n"
                f"Light source: {state.get('light_source_position') or 'not specified'}\n"
                f"Pending fix category: {state.get('pending_fix_category') or 'none'}\n"
                f"Latest verified visual findings: {latest_findings or ['none yet']}\n"
                f"Recent dialogue: {conv[-6:]}\n"
                f"Student spoken/typed question: {q_clean}"
            )
            try:
                llm_out = await provider.generate_structured_text(
                    system_prompt=LIVE_VOICE_QA_SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                    output_schema=LiveTutorAnswerOutput,
                )
                answer_he = llm_out.answer_he.strip()
                if llm_out.next_check_he:
                    answer_he = f"{answer_he} {llm_out.next_check_he.strip()}"
                wants_demo = wants_demo or bool(llm_out.show_demo)
                if llm_out.demo_skill_id:
                    demo_skill_id = normalize_skill_id(llm_out.demo_skill_id)
                session.estimated_cost_usd += ESTIMATED_TEXT_CALL_USD
            except Exception as exc:
                logger.exception("Live voice Q&A provider failed (explicit error, no silent mock fallback): %s", exc)
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                return {
                    "status": "provider_failed",
                    "session_id": session.id,
                    "step_index": session.current_step_index,
                    "input_mode": input_mode,
                    "question": q_clean,
                    "provider_error": f"קריאת המודל ({meta['model_provider']}) נכשלה במענה הקולי: {exc}",
                    "fallback_options": [
                        {"level": 1, "label_he": "מעבר לרמה 1 — תרגול שלב-אחר-שלב לפי דרישה"},
                        {"level": 2, "label_he": "מעבר לרמה 2 — ניטור צילומים תקופתי"},
                    ],
                    "latency_ms": latency_ms,
                    **meta,
                }
        else:
            techniques = list_techniques(skill_id=session.skill_id)
            mistakes = list_common_mistakes(skill_id=session.skill_id)
            tech_tip = techniques[0]["summary_he"] if techniques else "התחל בקווי בנייה בהירים ובדוק זוויות לפני ההדגשה."
            mistake_tip = mistakes[0]["fix_he"] if mistakes else "בדוק צעד אחד בלבד לפני שאתה ממשיך לשלב הבא."
            finding_ctx = f" (ממצא אחרון: {latest_findings[0]})" if latest_findings else ""
            answer_he = (
                f"בהקשר של השלב הנוכחי ({step_goal}) במיומנות {skill_name}{finding_ctx}: "
                f"{tech_tip} {mistake_tip}"
            )
            if state.get("pending_fix_category"):
                answer_he += " אחרי שתבצע את התיקון, עצור לרגע מול המצלמה ואבדוק איתך שהבעיה נפתרה."

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        state["last_utterance_he"] = answer_he
        conv.append({"role": "student", "mode": input_mode, "text": q_clean})
        conv.append({"role": "tutor", "text": answer_he})
        state["conversation_history"] = conv[-16:]
        session.state_json = state
        self.db.commit()

        self._record_event(
            session_id=session.id,
            event_type="student_question_answered",
            step_index=session.current_step_index,
            intervened=True,
            latency_ms=latency_ms,
            payload={"input_mode": input_mode, "question": q_clean, "answer_he": answer_he},
        )

        demo = (
            build_skill_demonstration(
                demo_skill_id,
                light_source_position=state.get("light_source_position"),
            )
            if wants_demo or session.level == 3
            else None
        )

        return {
            "status": "success",
            "session_id": session.id,
            "step_index": session.current_step_index,
            "input_mode": input_mode,
            "question": q_clean,
            "answer_he": answer_he,
            "speech_text_he": None if session.is_muted else answer_he,
            "allow_barge_in": True,
            "svg_demonstration": demo,
            "latency_ms": latency_ms,
            "within_latency_target": latency_ms <= LATENCY_TARGET_VOICE_QA_MS,
            **meta,
        }

    def list_events(self, session_id: str, limit: int = 50) -> list[dict[str, Any]]:
        rows = (
            self.db.execute(
                select(models.CoachingEvent)
                .where(models.CoachingEvent.session_id == session_id)
                .order_by(models.CoachingEvent.created_at.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )
        return [
            {
                "event_id": r.id,
                "event_type": r.event_type,
                "step_index": r.step_index,
                "frame_fingerprint": r.frame_fingerprint,
                "change_score": r.change_score,
                "intervened": r.intervened,
                "suppression_reason": r.suppression_reason,
                "latency_ms": r.latency_ms,
                "payload": r.payload_json,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]

    def _update_avg_latency(self, session: models.CoachingSession, latency_ms: float) -> None:
        n = max(1, session.total_frames_analyzed)
        prev = session.avg_latency_ms or 0.0
        session.avg_latency_ms = ((prev * (n - 1)) + latency_ms) / n

    def _record_event(
        self,
        *,
        session_id: str,
        event_type: str,
        step_index: int,
        frame_fingerprint: str | None = None,
        change_score: float | None = None,
        intervened: bool = False,
        suppression_reason: str | None = None,
        latency_ms: float | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        ev = models.CoachingEvent(
            id=f"cev_{uuid4().hex[:12]}",
            session_id=session_id,
            event_type=event_type,
            step_index=step_index,
            frame_fingerprint=frame_fingerprint,
            change_score=change_score,
            intervened=intervened,
            suppression_reason=suppression_reason,
            latency_ms=latency_ms,
            payload_json=payload or {},
        )
        self.db.add(ev)
        self.db.commit()

    def _skill_name(self, skill_id: str) -> str:
        node = get_skill(skill_id)
        return node.name_he if node else skill_id
