from __future__ import annotations

import base64
import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.coaching.session_manager import CoachingSessionManager
from drawmentor.config import get_settings
from drawmentor.db.session import get_db
from drawmentor.dependencies import get_model_provider
from drawmentor.knowledge_base import (
    add_custom_entry,
    delete_custom_entry,
    get_knowledge_base,
    list_common_mistakes,
    list_exercises,
    list_teaching_rules,
    list_techniques,
    search_knowledge_base,
)
from drawmentor.planner import PACE_SETTINGS, build_personalized_plan
from drawmentor.rate_limit import enforce_daily_ai_budget, enforce_rate_limit, record_api_usage
from drawmentor.repositories import DrawMentorRepository
from drawmentor.security import AuthPrincipal, decode_access_token, enforce_student_access, get_current_principal
from drawmentor.services.llm_wiki_bridge import LLMWikiBridge
from drawmentor.skill_graph import get_skill_graph_payload, normalize_skill_id
from drawmentor.svg_demos import build_skill_demonstration

tutor_router = APIRouter()


class PlanPreferencesRequest(BaseModel):
    pace: str | None = None
    selected_focus_skill: str | None = None
    learning_goals: list[str] | None = None


class ConsciousSkipRequest(BaseModel):
    skill_id: str
    reason: str = "דילוג מודע על ידי התלמיד"


class PracticeLogRequest(BaseModel):
    skill_id: str
    duration_seconds: int = Field(ge=1)
    difficulty_level: int = Field(default=1, ge=1, le=3)
    coaching_level: int = Field(default=0, ge=0, le=3)
    drawing_id: str | None = None
    notes: str | None = None


class CreateCoachingSessionRequest(BaseModel):
    student_id: str
    level: int = Field(ge=1, le=3)
    skill_id: str = "perspective.one_point"
    exercise_id: str | None = None
    media_consent_granted: bool = False
    interval_seconds: int = Field(default=5, ge=2, le=60)
    feedback_frequency: str = "medium"
    light_source_position: str | None = None


class CoachingControlsRequest(BaseModel):
    status: str | None = None
    media_consent_granted: bool | None = None
    interval_seconds: int | None = None
    feedback_frequency: str | None = None
    is_muted: bool | None = None
    camera_active: bool | None = None
    mic_active: bool | None = None
    barge_in: bool = False


class CoachingQuestionRequest(BaseModel):
    question_text: str
    input_mode: str = "voice"


class CoachingSkipStepRequest(BaseModel):
    reason: str = "דילוג מודע של התלמיד"


class CustomKBEntryRequest(BaseModel):
    section: str  # "techniques" | "exercises" | "common_mistakes" | "teaching_rules"
    entry: dict[str, Any]


def _make_coaching_manager(db: Session, provider=None) -> CoachingSessionManager:
    active_provider = provider or get_model_provider()
    return CoachingSessionManager(
        db=db,
        assessment_agent=AssessmentAgent(active_provider),
        teaching_agent=TeachingAgent(active_provider),
    )


@tutor_router.get("/model-status")
def get_model_status(provider=Depends(get_model_provider)) -> dict[str, Any]:
    settings = get_settings()
    is_mock = bool(getattr(provider, "is_mock", False))
    mode = "mock" if is_mock else "openai"
    return {
        "model_provider": mode,
        "is_mock": is_mock,
        "model_name": "mock-deterministic" if is_mock else settings.openai_model,
        "openai_key_configured": bool(settings.openai_api_key),
        "silent_mock_fallback_disabled": True,
        "banner_he": (
            "מצב Mock פעיל — תוצאות סימולציה לבדיקות בלבד (אינו אבחון AI אמיתי)"
            if is_mock
            else f"מצב OpenAI אמיתי פעיל ({settings.openai_model}) — שגיאות ידווחו במפורש ללא fallback שקט"
        ),
    }


@tutor_router.get("/skills/graph")
def get_skills_graph(
    student_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    history: dict[str, list[float]] = {}
    if student_id:
        history = DrawMentorRepository(db).skill_score_history(student_id)
    return get_skill_graph_payload(history)


@tutor_router.get("/students/{student_id}/plan")
def get_student_personalized_plan(
    student_id: str,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    enforce_student_access(student_id, principal)
    repo = DrawMentorRepository(db)
    student = repo.get_student(student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    history = repo.skill_score_history(student_id)
    decisions = repo.list_student_decisions(student_id, limit=1)
    return build_personalized_plan(
        student_id=student.id,
        experience_level=student.experience_level,
        learning_goals=list(student.learning_goals or []),
        skill_scores_history=history,
        preferences=dict(student.preferences_json or {}),
        latest_decision=decisions[0] if decisions else None,
    )


@tutor_router.post("/students/{student_id}/plan/preferences")
def update_student_plan_preferences(
    student_id: str,
    request: PlanPreferencesRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    repo = DrawMentorRepository(db)
    student = repo.get_student(student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    prefs = dict(student.preferences_json or {})
    if request.pace is not None:
        if request.pace not in PACE_SETTINGS:
            raise HTTPException(status_code=400, detail="invalid_pace")
        prefs["pace"] = request.pace
    if request.selected_focus_skill is not None:
        prefs["selected_focus_skill"] = normalize_skill_id(request.selected_focus_skill) if request.selected_focus_skill else None
    if request.learning_goals is not None:
        student.learning_goals = list(request.learning_goals)
    student.preferences_json = prefs
    db.commit()
    db.refresh(student)
    return get_student_personalized_plan(student_id, db)


@tutor_router.post("/students/{student_id}/plan/skip")
def conscious_skip_skill(
    student_id: str,
    request: ConsciousSkipRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    repo = DrawMentorRepository(db)
    student = repo.get_student(student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    canon = normalize_skill_id(request.skill_id)
    prefs = dict(student.preferences_json or {})
    skipped = list(prefs.get("skipped_skills", []))
    if canon not in skipped:
        skipped.append(canon)
    prefs["skipped_skills"] = skipped
    student.preferences_json = prefs
    db.commit()

    repo.save_student_decision(
        student_id=student_id,
        drawing_id=None,
        lesson_id=student.current_lesson_id,
        decision={
            "rule_id": "RULE_STUDENT_CONSCIOUS_SKIP",
            "action": "conscious_skip",
            "target_skill_id": canon,
            "recommended_exercise_id": f"skipped_{canon}",
            "rationale_he": f"דילוג מודע של התלמיד על {canon}: {request.reason}",
            "evidence_summary": [f"reason={request.reason}"],
            "confidence": 1.0,
        },
    )
    return get_student_personalized_plan(student_id, db)


@tutor_router.get("/students/{student_id}/decisions")
def list_decisions(student_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    repo = DrawMentorRepository(db)
    if repo.get_student(student_id) is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    return {"student_id": student_id, "decisions": repo.list_student_decisions(student_id)}


@tutor_router.post("/students/{student_id}/practice-log")
def log_practice_time(
    student_id: str,
    request: PracticeLogRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    repo = DrawMentorRepository(db)
    if repo.get_student(student_id) is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    rec = repo.save_practice_log(
        student_id=student_id,
        drawing_id=request.drawing_id,
        skill_id=request.skill_id,
        difficulty_level=request.difficulty_level,
        duration_seconds=request.duration_seconds,
        coaching_level=request.coaching_level,
        notes=request.notes,
    )
    return {"practice_log_id": rec.id, "summary": repo.get_practice_summary(student_id)}


@tutor_router.get("/students/{student_id}/analytics")
def get_student_analytics(
    student_id: str,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    enforce_student_access(student_id, principal)
    repo = DrawMentorRepository(db)
    student = repo.get_student(student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    history = repo.skill_score_history(student_id)
    decisions = repo.list_student_decisions(student_id, limit=25)
    plan = build_personalized_plan(
        student_id=student.id,
        experience_level=student.experience_level,
        learning_goals=list(student.learning_goals or []),
        skill_scores_history=history,
        preferences=dict(student.preferences_json or {}),
        latest_decision=decisions[0] if decisions else None,
    )
    return {
        "student_id": student_id,
        "experience_level": student.experience_level,
        "skill_graph": plan["skill_graph"],
        "recurring_difficulties": plan["recurring_difficulties"],
        "recurring_mistakes": repo.get_recurring_mistakes(student_id),
        "skill_trends": repo.get_skill_trends(student_id),
        "practice_summary": repo.get_practice_summary(student_id),
        "same_difficulty_comparisons": repo.get_same_difficulty_comparisons(student_id),
        "decisions": decisions,
        "personalized_plan": plan,
    }


@tutor_router.get("/students/{student_id}/diagnostic-plan")
def get_initial_diagnostic_plan(
    student_id: str,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    """Guided multi-skill Initial Diagnostic intake flow for establishing baseline Skill Graph mastery."""
    enforce_student_access(student_id, principal)
    repo = DrawMentorRepository(db)
    student = repo.get_student(student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    history = repo.skill_score_history(student_id)
    return {
        "student_id": student_id,
        "completed_observations": sum(len(v) for v in history.values()),
        "recommended_for_student": len(history) == 0,
        "diagnosis_mode": "initial_diagnostic",
        "title_he": "אבחון ראשוני מונחה — מיפוי נקודת הפתיחה בגרף המיומנויות",
        "task_description_he": (
            "צייר על דף אחד: (1) שלושה קווים ישרים בין נקודות, (2) קובייה פשוטה אחת בפרספקטיבה, "
            "ו-(3) כוס או גליל קטן עם הצללה בסיסית מצד אחד (מקור אור משמאל למעלה)."
        ),
        "student_intent_he": "אבחון בסיס למיפוי רמת שליטה בקו, פרופורציה, צורות בסיסיות, פרספקטיבה ואור וצל.",
        "light_source_position_he": "מלמעלה משמאל ומקדימה",
        "requested_categories": [
            "line_control",
            "proportion",
            "basic_shapes",
            "perspective.one_point",
            "light_and_shadow",
        ],
        "estimated_minutes": 10,
    }


@tutor_router.get("/demos/svg/{skill_id:path}")
def get_svg_demo(
    skill_id: str,
    light_source: str | None = Query(default=None),
) -> dict[str, Any]:
    return build_skill_demonstration(skill_id, light_source_position=light_source)


@tutor_router.get("/knowledge-base")
def query_knowledge_base(
    skill_id: str | None = Query(default=None),
    difficulty_level: int | None = Query(default=None),
    q: str | None = Query(default=None),
) -> dict[str, Any]:
    if q:
        return search_knowledge_base(q)
    if skill_id or difficulty_level is not None:
        return {
            "skill_id": skill_id,
            "difficulty_level": difficulty_level,
            "techniques": list_techniques(skill_id=skill_id),
            "exercises": list_exercises(skill_id=skill_id, difficulty_level=difficulty_level),
            "common_mistakes": list_common_mistakes(skill_id=skill_id),
            "teaching_rules": list_teaching_rules(),
        }
    return get_knowledge_base()


@tutor_router.get("/knowledge-base/wiki")
def query_llm_wiki(q: str = Query(default="")) -> dict[str, Any]:
    bridge = LLMWikiBridge()
    if not q.strip():
        return bridge.status()
    return bridge.search_notes(q)


@tutor_router.post("/knowledge-base/entries")
def create_kb_entry(
    request: CustomKBEntryRequest,
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    try:
        created = add_custom_entry(request.section, request.entry)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "created", "section": request.section, "entry": created}


@tutor_router.delete("/knowledge-base/entries/{section}/{entry_id}")
def remove_kb_entry(
    section: str,
    entry_id: str,
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    try:
        removed = delete_custom_entry(section, entry_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not removed:
        raise HTTPException(status_code=404, detail="kb_entry_not_found")
    return {"status": "deleted", "section": section, "entry_id": entry_id}


# --- REAL-TIME COACHING (LEVELS 1, 2, 3) ---

@tutor_router.post("/coaching/sessions")
def create_coaching_session(
    request: CreateCoachingSessionRequest,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    enforce_student_access(request.student_id, principal)
    mgr = _make_coaching_manager(db)
    try:
        return mgr.create_session(
            student_id=request.student_id,
            level=request.level,
            skill_id=request.skill_id,
            exercise_id=request.exercise_id,
            media_consent_granted=request.media_consent_granted,
            interval_seconds=request.interval_seconds,
            feedback_frequency=request.feedback_frequency,
            light_source_position=request.light_source_position,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@tutor_router.get("/coaching/sessions/{session_id}")
def get_coaching_session(session_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    mgr = _make_coaching_manager(db)
    try:
        return mgr.serialize_session(mgr.get_session(session_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@tutor_router.get("/students/{student_id}/coaching/sessions")
def list_student_coaching_sessions(student_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    mgr = _make_coaching_manager(db)
    return {"student_id": student_id, "sessions": mgr.list_sessions(student_id)}


@tutor_router.post("/coaching/sessions/{session_id}/controls")
def update_coaching_controls(
    session_id: str,
    request: CoachingControlsRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    mgr = _make_coaching_manager(db)
    try:
        return mgr.update_controls(
            session_id,
            status=request.status,
            media_consent_granted=request.media_consent_granted,
            interval_seconds=request.interval_seconds,
            feedback_frequency=request.feedback_frequency,
            is_muted=request.is_muted,
            camera_active=request.camera_active,
            mic_active=request.mic_active,
            barge_in=request.barge_in,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@tutor_router.post("/coaching/sessions/{session_id}/repeat")
def repeat_coaching_utterance(session_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    mgr = _make_coaching_manager(db)
    try:
        return mgr.repeat_last(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@tutor_router.post("/coaching/sessions/{session_id}/skip-step")
def skip_coaching_step(
    session_id: str,
    request: CoachingSkipStepRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    mgr = _make_coaching_manager(db)
    try:
        return mgr.conscious_skip_step(session_id, reason=request.reason)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@tutor_router.post("/coaching/sessions/{session_id}/step-capture")
async def coaching_level1_step_capture(
    session_id: str,
    file: UploadFile = File(...),
    student_note: str | None = Form(default=None),
    image_quality_hint: str | None = Form(default=None),
    db: Session = Depends(get_db),
    provider=Depends(get_model_provider),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    mgr = _make_coaching_manager(db, provider)
    try:
        sess_row = mgr.get_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    enforce_student_access(sess_row.student_id, principal)
    enforce_rate_limit(bucket_key=sess_row.student_id, is_ai_endpoint=True)
    is_mock = bool(getattr(provider, "is_mock", False))
    est_cost = 0.0 if is_mock else 0.0031
    enforce_daily_ai_budget(db, student_id=sess_row.student_id, estimated_call_cost_usd=est_cost, is_mock=is_mock)

    image_bytes = await file.read()
    res = await mgr.submit_step_capture(
        session_id=session_id,
        image_bytes=image_bytes,
        mime_type=file.content_type or "image/png",
        student_note=student_note,
        image_quality_hint=image_quality_hint,
    )
    record_api_usage(
        db,
        student_id=sess_row.student_id,
        endpoint="/coaching/step-capture",
        model_provider=res.get("model_provider", "mock"),
        model_name=res.get("model_name"),
        estimated_cost_usd=est_cost if res.get("status") == "success" and not is_mock else 0.0,
        latency_ms=float(res.get("latency_ms", 0.0)),
        status_code=200 if res.get("status") != "provider_failed" else 502,
    )
    return res


@tutor_router.post("/coaching/sessions/{session_id}/frame")
async def coaching_camera_frame(
    session_id: str,
    file: UploadFile = File(...),
    image_quality_hint: str | None = Form(default=None),
    client_metrics_json: str | None = Form(default=None),
    student_activity_state: str = Form(default="drawing"),
    bypass_cooldown: bool = Form(default=False),
    db: Session = Depends(get_db),
    provider=Depends(get_model_provider),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    mgr = _make_coaching_manager(db, provider)
    try:
        sess_row = mgr.get_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    enforce_student_access(sess_row.student_id, principal)
    enforce_rate_limit(bucket_key=sess_row.student_id, is_ai_endpoint=True)
    is_mock = bool(getattr(provider, "is_mock", False))
    est_cost = 0.0 if is_mock else 0.0025
    enforce_daily_ai_budget(db, student_id=sess_row.student_id, estimated_call_cost_usd=est_cost, is_mock=is_mock)

    image_bytes = await file.read()
    client_metrics = None
    if client_metrics_json:
        try:
            client_metrics = json.loads(client_metrics_json)
        except json.JSONDecodeError:
            client_metrics = None
    res = await mgr.process_camera_frame(
        session_id=session_id,
        image_bytes=image_bytes,
        mime_type=file.content_type or "image/png",
        image_quality_hint=image_quality_hint,
        client_metrics=client_metrics,
        student_activity_state=student_activity_state,
        bypass_cooldown=bypass_cooldown,
    )
    if res.get("analyzed"):
        record_api_usage(
            db,
            student_id=sess_row.student_id,
            endpoint="/coaching/frame",
            model_provider=res.get("model_provider", "mock"),
            model_name=res.get("model_name"),
            estimated_cost_usd=est_cost if not is_mock else 0.0,
            latency_ms=float(res.get("latency_ms", 0.0)),
            status_code=200 if res.get("status") != "provider_failed" else 502,
        )
    return res


@tutor_router.post("/coaching/sessions/{session_id}/question")
async def coaching_student_question(
    session_id: str,
    request: CoachingQuestionRequest,
    db: Session = Depends(get_db),
    provider=Depends(get_model_provider),
) -> dict[str, Any]:
    mgr = _make_coaching_manager(db, provider)
    try:
        return await mgr.answer_student_question(
            session_id=session_id,
            question_text=request.question_text,
            input_mode=request.input_mode,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@tutor_router.post("/coaching/sessions/{session_id}/transcribe")
async def coaching_server_stt_transcribe(
    session_id: str,
    file: UploadFile = File(...),
    language: str = Form(default="he"),
    ask_immediately: bool = Form(default=True),
    db: Session = Depends(get_db),
    provider=Depends(get_model_provider),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    """Level 3 server-side audio transcription fallback when browser Web Speech API is unavailable."""
    from drawmentor.coaching.voice_stt import transcribe_audio_bytes

    mgr = _make_coaching_manager(db, provider)
    try:
        sess_row = mgr.get_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    enforce_student_access(sess_row.student_id, principal)
    if not sess_row.media_consent_granted:
        raise HTTPException(status_code=403, detail="media_consent_required")

    audio_bytes = await file.read()
    stt = await transcribe_audio_bytes(
        audio_bytes=audio_bytes,
        filename=file.filename or "voice.webm",
        mime_type=file.content_type or "audio/webm",
        language=language,
    )
    out: dict[str, Any] = {"session_id": session_id, "stt": stt.to_dict()}
    if stt.status == "success" and stt.transcript and ask_immediately:
        out["tutor_response"] = await mgr.answer_student_question(
            session_id=session_id,
            question_text=stt.transcript,
            input_mode="voice_server_stt",
        )
    return out


@tutor_router.get("/coaching/sessions/{session_id}/events")
def list_coaching_events(session_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    mgr = _make_coaching_manager(db)
    try:
        mgr.get_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"session_id": session_id, "events": mgr.list_events(session_id)}


@tutor_router.websocket("/ws/coaching/{session_id}")
async def coaching_realtime_websocket(
    websocket: WebSocket,
    session_id: str,
    db: Session = Depends(get_db),
    provider=Depends(get_model_provider),
) -> None:
    """Level 3 bidirectional real-time WebSocket channel (camera frames, voice Q&A, barge-in, controls)."""
    settings = get_settings()
    mgr = _make_coaching_manager(db, provider)
    try:
        sess_row = mgr.get_session(session_id)
    except KeyError:
        await websocket.accept()
        await websocket.send_json({"type": "error", "detail": "session_not_found"})
        await websocket.close(code=4404)
        return

    if settings.effective_auth_mode == "token":
        token = websocket.query_params.get("token")
        if not token:
            auth_h = websocket.headers.get("authorization") or ""
            if auth_h.lower().startswith("bearer "):
                token = auth_h[7:].strip()
        try:
            principal = decode_access_token(token or "")
            if principal.role != "admin" and principal.student_id != sess_row.student_id:
                await websocket.close(code=4403)
                return
        except Exception:
            await websocket.close(code=4401)
            return

    await websocket.accept()
    session_payload = mgr.serialize_session(sess_row)

    await websocket.send_json({"type": "session_connected", "session": session_payload})
    try:
        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
            elif msg_type == "barge_in":
                updated = mgr.update_controls(session_id, barge_in=True)
                await websocket.send_json({"type": "barge_in_ack", "session": updated})
            elif msg_type == "controls":
                updated = mgr.update_controls(
                    session_id,
                    status=msg.get("status"),
                    media_consent_granted=msg.get("media_consent_granted"),
                    interval_seconds=msg.get("interval_seconds"),
                    feedback_frequency=msg.get("feedback_frequency"),
                    is_muted=msg.get("is_muted"),
                    camera_active=msg.get("camera_active"),
                    mic_active=msg.get("mic_active"),
                )
                await websocket.send_json({"type": "controls_updated", "session": updated})
            elif msg_type == "repeat":
                rep = mgr.repeat_last(session_id)
                await websocket.send_json({"type": "repeat_utterance", **rep})
            elif msg_type == "voice_question":
                ans = await mgr.answer_student_question(
                    session_id=session_id,
                    question_text=str(msg.get("text", "")),
                    input_mode=str(msg.get("input_mode", "voice")),
                )
                await websocket.send_json({"type": "tutor_answer", **ans})
            elif msg_type == "camera_frame":
                b64 = msg.get("image_base64", "")
                if "," in b64:
                    b64 = b64.split(",", 1)[1]
                raw = base64.b64decode(b64) if b64 else b""
                res = await mgr.process_camera_frame(
                    session_id=session_id,
                    image_bytes=raw,
                    mime_type=str(msg.get("mime_type", "image/png")),
                    image_quality_hint=msg.get("image_quality_hint"),
                    client_metrics=msg.get("client_metrics"),
                    student_activity_state=str(msg.get("student_activity_state", "drawing")),
                    bypass_cooldown=bool(msg.get("bypass_cooldown", False)),
                )
                await websocket.send_json({"type": "frame_result", **res})
            else:
                await websocket.send_json({"type": "error", "detail": f"unknown_message_type:{msg_type}"})
    except WebSocketDisconnect:
        return
