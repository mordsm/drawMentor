from __future__ import annotations

import json
import time
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from drawmentor.db import models
from drawmentor.db.session import get_db
from drawmentor.dependencies import get_image_storage, get_model_provider
from drawmentor.rate_limit import enforce_daily_ai_budget, enforce_rate_limit, record_api_usage
from drawmentor.security import AuthPrincipal, enforce_student_access, get_current_principal
from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.contracts import AgentRequest, AgentResponse
from drawmentor.curriculum import (
    get_lesson,
    get_next_lesson_id,
    load_curriculum,
    rubric_label_he,
    score_to_rubric_level,
)
from drawmentor.repositories import StudentRepository
from drawmentor.schemas.assessment import AssessmentInput, AssessmentOutput
from drawmentor.schemas.api import (
    CreateStudentRequest,
    DrawingResponse,
    FeedbackHistoryItem,
    FeedbackRequest,
    FeedbackResponse,
    LearningModeRequest,
    LessonDecisionRequest,
    SkillProgressItem,
    StudentResponse,
    UpdateStudentRequest,
)
from drawmentor.schemas.teaching import TeachingInput, TeachingOutput
from drawmentor.services.image_storage import ImageStorageService
from drawmentor.workflow import DrawingFeedbackWorkflow

router = APIRouter()

ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 8 * 1024 * 1024


@router.get("/health")
def health(provider=Depends(get_model_provider)) -> dict:
    from drawmentor.config import get_settings

    settings = get_settings()
    is_mock = bool(getattr(provider, "is_mock", False))
    mode = "mock" if is_mock else "openai"
    return {
        "status": "ok",
        "service": "drawmentor",
        "model_provider": mode,
        "is_mock": is_mock,
        "model_name": "mock-deterministic" if is_mock else settings.openai_model,
        "openai_key_configured": bool(settings.openai_api_key),
        "mode_label_he": (
            "מצב בדיקות (Mock) — אינו אבחון ראייה אמיתי"
            if is_mock
            else f"מודל אמיתי פעיל (OpenAI: {settings.openai_model})"
        ),
    }


@router.post("/students", response_model=StudentResponse)
def create_student(
    request: CreateStudentRequest,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> StudentResponse:
    enforce_student_access(request.student_id, principal)
    student = StudentRepository(db).create_or_update(
        student_id=request.student_id,
        display_name=request.display_name,
        experience_level=request.experience_level,
        preferred_feedback_length=request.preferred_feedback_length,
        preferred_tone=request.preferred_tone,
        learning_goals=request.learning_goals,
        preferences=request.preferences,
        privacy_consent=request.privacy_consent,
        current_week=request.current_week,
        current_lesson_id=request.current_lesson_id,
        learning_mode=request.learning_mode,
    )
    return _student_response(student)


@router.get("/students/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: str,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> StudentResponse:
    enforce_student_access(student_id, principal)
    student = StudentRepository(db).get(student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    return _student_response(student)


@router.patch("/students/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: str,
    request: UpdateStudentRequest,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> StudentResponse:
    enforce_student_access(student_id, principal)
    changes = request.model_dump(exclude_unset=True)
    if "preferences" in changes:
        changes["preferences_json"] = changes.pop("preferences")
    student = StudentRepository(db).update(student_id, changes)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    return _student_response(student)


def _student_response(student: models.Student) -> StudentResponse:
    return StudentResponse(
        student_id=student.id,
        display_name=student.display_name,
        experience_level=student.experience_level,
        preferred_feedback_length=student.preferred_feedback_length,
        preferred_tone=student.preferred_tone,
        learning_goals=student.learning_goals or [],
        preferences=student.preferences_json or {},
        privacy_consent=student.privacy_consent,
        current_week=student.current_week or 1,
        current_lesson_id=student.current_lesson_id or "w1_d1",
        learning_mode=student.learning_mode or "guided",
    )


def _drawing_response(row: models.Drawing) -> DrawingResponse:
    return DrawingResponse(
        drawing_id=row.id,
        student_id=row.student_id,
        storage_url=row.storage_url,
        mime_type=row.mime_type,
        task_description=row.task_description,
        student_intent=row.student_intent,
        medium=row.medium,
        preprocessing_metadata=row.metadata_json,
        lesson_id=row.lesson_id,
        lesson_stage=row.lesson_stage,
        parent_drawing_id=row.parent_drawing_id,
        attempt_number=row.attempt_number or 1,
        is_baseline=bool(row.is_baseline),
        created_at=row.created_at.isoformat() if row.created_at else None,
    )


@router.post("/drawings", response_model=DrawingResponse)
async def upload_drawing(
    student_id: str = Form(...),
    task_description: str = Form(...),
    student_intent: str | None = Form(None),
    medium: str = Form("pencil"),
    preprocessing_metadata: str | None = Form(None),
    lesson_id: str | None = Form(None),
    lesson_stage: str | None = Form(None),
    parent_drawing_id: str | None = Form(None),
    is_baseline: bool = Form(False),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    storage: ImageStorageService = Depends(get_image_storage),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> DrawingResponse:
    enforce_student_access(student_id, principal)
    student = db.get(models.Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    content = await file.read()
    mime_type = file.content_type or "application/octet-stream"
    if not content:
        raise HTTPException(status_code=400, detail="empty_file")
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="file_too_large")
    if mime_type not in ALLOWED_IMAGE_MIME_TYPES:
        raise HTTPException(status_code=415, detail="unsupported_image_type")
    metadata = _parse_preprocessing_metadata(preprocessing_metadata)
    resolved_lesson_id = lesson_id or (metadata.get("lesson_id") if metadata else None) or student.current_lesson_id or "w1_d1"
    resolved_parent_id = parent_drawing_id or (metadata.get("parent_drawing_id") if metadata else None)

    attempt_number = 1
    if resolved_parent_id:
        parent = db.get(models.Drawing, resolved_parent_id)
        if parent is not None:
            attempt_number = (parent.attempt_number or 1) + 1
            if not lesson_id and parent.lesson_id:
                resolved_lesson_id = parent.lesson_id
    else:
        existing_for_lesson = db.scalar(
            select(func.count(models.Drawing.id)).where(
                models.Drawing.student_id == student_id,
                models.Drawing.lesson_id == resolved_lesson_id,
            )
        )
        if existing_for_lesson:
            attempt_number = int(existing_for_lesson) + 1

    total_student_drawings = db.scalar(
        select(func.count(models.Drawing.id)).where(models.Drawing.student_id == student_id)
    )
    baseline_flag = bool(is_baseline or total_student_drawings == 0 or resolved_lesson_id in {"w1_d1", "w1_d5"})

    image = await storage.save(
        content=content,
        filename=file.filename or "drawing.bin",
        mime_type=mime_type,
    )
    row = models.Drawing(
        id=f"drawing_{uuid4().hex}",
        student_id=student_id,
        image_path=storage.load_path(image.image_id).as_posix(),
        storage_url=image.storage_url,
        mime_type=image.mime_type,
        task_description=task_description,
        student_intent=student_intent,
        medium=medium,
        metadata_json=metadata,
        lesson_id=resolved_lesson_id,
        lesson_stage=lesson_stage or "practice",
        parent_drawing_id=resolved_parent_id,
        attempt_number=attempt_number,
        is_baseline=baseline_flag,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _drawing_response(row)


@router.get("/students/{student_id}/drawings", response_model=list[DrawingResponse])
def list_student_drawings(
    student_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[DrawingResponse]:
    student = db.get(models.Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    rows = (
        db.scalars(
            select(models.Drawing)
            .where(models.Drawing.student_id == student_id)
            .order_by(models.Drawing.created_at.desc())
            .limit(limit)
        )
        .all()
    )
    return [_drawing_response(row) for row in rows]


def _parse_preprocessing_metadata(raw_metadata: str | None) -> dict | None:
    if not raw_metadata:
        return None
    try:
        parsed = json.loads(raw_metadata)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="invalid_preprocessing_metadata") from exc
    if not isinstance(parsed, dict):
        raise HTTPException(status_code=400, detail="invalid_preprocessing_metadata")
    return parsed


@router.post("/feedback", response_model=FeedbackResponse)
async def request_feedback(
    request: FeedbackRequest,
    db: Session = Depends(get_db),
    provider=Depends(get_model_provider),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> FeedbackResponse:
    enforce_student_access(request.student_id, principal)
    enforce_rate_limit(bucket_key=request.student_id, is_ai_endpoint=True)
    is_mock = bool(getattr(provider, "is_mock", False))
    est_cost = 0.0 if is_mock else 0.0031
    enforce_daily_ai_budget(
        db,
        student_id=request.student_id,
        estimated_call_cost_usd=est_cost,
        is_mock=is_mock,
    )
    t0 = time.perf_counter()
    workflow = DrawingFeedbackWorkflow(
        db=db,
        assessment_agent=AssessmentAgent(provider),
        teaching_agent=TeachingAgent(provider),
    )
    try:
        resp = await workflow.run(request)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    record_api_usage(
        db,
        student_id=request.student_id,
        endpoint="/feedback",
        model_provider=resp.model_provider,
        model_name=resp.model_name,
        estimated_cost_usd=est_cost if resp.status == "success" and not resp.is_mock else 0.0,
        latency_ms=elapsed_ms,
        status_code=200 if resp.status != "provider_failed" else 502,
    )
    return resp


@router.get("/students/{student_id}/feedback", response_model=list[FeedbackHistoryItem])
def list_student_feedback(
    student_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> list[FeedbackHistoryItem]:
    enforce_student_access(student_id, principal)
    student = db.get(models.Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    rows = (
        db.execute(
            select(models.Assessment, models.TeachingFeedback)
            .join(models.Drawing, models.Drawing.id == models.Assessment.drawing_id)
            .outerjoin(models.TeachingFeedback, models.TeachingFeedback.assessment_id == models.Assessment.id)
            .where(models.Drawing.student_id == student_id)
            .order_by(models.Assessment.created_at.desc())
            .limit(limit)
        )
        .all()
    )
    return [
        FeedbackHistoryItem(
            request_id=assessment.request_id,
            assessment_id=assessment.id,
            teaching_feedback_id=teaching.id if teaching else None,
            status="success" if teaching else "assessment_only",
            confidence=teaching.confidence if teaching else assessment.confidence,
        )
        for assessment, teaching in rows
    ]


@router.get("/students/{student_id}/skills", response_model=list[SkillProgressItem])
def list_student_skill_progress(
    student_id: str,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> list[SkillProgressItem]:
    enforce_student_access(student_id, principal)
    student = db.get(models.Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    rows = (
        db.execute(
            select(
                models.StudentSkillObservation.skill_id,
                func.count(models.StudentSkillObservation.id),
                func.avg(models.StudentSkillObservation.score),
            )
            .where(models.StudentSkillObservation.student_id == student_id)
            .group_by(models.StudentSkillObservation.skill_id)
        )
        .all()
    )
    progress: list[SkillProgressItem] = []
    for skill_id, count, average_score in rows:
        latest = db.scalar(
            select(models.StudentSkillObservation)
            .where(
                models.StudentSkillObservation.student_id == student_id,
                models.StudentSkillObservation.skill_id == skill_id,
            )
            .order_by(models.StudentSkillObservation.created_at.desc())
            .limit(1)
        )
        if latest is None:
            continue
        avg_val = round(float(average_score), 3)
        obs_cnt = int(count)
        rubric_lvl = score_to_rubric_level(avg_val, obs_cnt)
        progress.append(
            SkillProgressItem(
                skill_id=skill_id,
                observation_count=obs_cnt,
                latest_score=latest.score,
                latest_confidence=latest.confidence,
                average_score=avg_val,
                rubric_level=rubric_lvl,
                rubric_label_he=rubric_label_he(rubric_lvl),
            )
        )
    return progress


@router.get("/curriculum")
def get_curriculum_catalog() -> dict:
    curriculum = load_curriculum()
    return {
        "program_title": curriculum["program_title"],
        "weeks_count": curriculum["weeks_count"],
        "days_per_week": curriculum["days_per_week"],
        "recommended_lesson_minutes": curriculum["recommended_lesson_minutes"],
        "rubric_levels": curriculum["rubric_levels"],
        "skills_catalog": curriculum["skills_catalog"],
        "weeks": curriculum["weeks"],
        "lessons": curriculum["lessons"],
    }


@router.get("/curriculum/lessons/{lesson_id}")
def get_curriculum_lesson(lesson_id: str) -> dict:
    lesson = get_lesson(lesson_id)
    if lesson is None:
        raise HTTPException(status_code=404, detail="lesson_not_found")
    return lesson


@router.get("/students/{student_id}/progress")
def get_student_full_progress(student_id: str, db: Session = Depends(get_db)) -> dict:
    student = db.get(models.Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")

    current_lesson_id = student.current_lesson_id or "w1_d1"
    active_lesson = get_lesson(current_lesson_id) or get_lesson("w1_d1")
    skills = list_student_skill_progress(student_id, db)

    lesson_rows = db.scalars(
        select(models.StudentLessonProgress)
        .where(models.StudentLessonProgress.student_id == student_id)
        .order_by(models.StudentLessonProgress.updated_at.desc())
    ).all()
    completed_lessons = [r.lesson_id for r in lesson_rows if r.status in {"completed", "manual_override"}]
    needs_practice_lessons = [r.lesson_id for r in lesson_rows if r.status == "needs_practice"]

    mastered_skills = [s.skill_id for s in skills if s.rubric_level >= 2]
    skills_to_improve = [s.skill_id for s in skills if s.rubric_level < 2]

    drawings = list_student_drawings(student_id, limit=30, db=db)
    comparison_pairs = _build_comparison_pairs(drawings)

    if skills_to_improve:
        focus_skill = skills_to_improve[0].split(".")[0]
        rec_text = f"מומלץ לתרגל ניסיון נוסף במיומנות '{focus_skill}' בשיעור {current_lesson_id} כדי להגיע לשליטה יציבה (רמה 2)."
    elif completed_lessons:
        next_lid = get_next_lesson_id(current_lesson_id)
        rec_text = f"הפגנת שליטה טובה! מומלץ להתקדם לשיעור הבא ({next_lid})."
    else:
        rec_text = f"התחל בשיעור הנוכחי ({current_lesson_id}) — עקוב אחר שלב ההדגמה והעלה את הציור הראשון שלך."

    personal_challenge = {
        "title": f"אתגר אישי מותאם לשבוע {student.current_week or 1}",
        "task_description": (
            f"צייר מהתבוננות עצמאית שני חפצים על השולחן (למשל ספל וקופסה) תוך שימוש בציר סימטריה, קווי בנייה בהירים ואליפסות מאוזנות."
        ),
        "target_skills": skills_to_improve or mastered_skills or ["line_quality", "proportion", "form"],
    }

    return {
        "student_id": student.id,
        "display_name": student.display_name or student.id,
        "current_week": student.current_week or 1,
        "current_lesson_id": current_lesson_id,
        "learning_mode": student.learning_mode or "guided",
        "active_lesson": active_lesson,
        "completed_lessons": completed_lessons,
        "needs_practice_lessons": needs_practice_lessons,
        "lesson_progress": [
            {
                "lesson_id": r.lesson_id,
                "week_number": r.week_number,
                "day_number": r.day_number,
                "status": r.status,
                "current_stage": r.current_stage,
                "attempts_count": r.attempts_count,
                "best_rubric_level": r.best_rubric_level,
                "teacher_decision": r.teacher_decision,
                "manual_override_used": r.manual_override_used,
            }
            for r in lesson_rows
        ],
        "skills": [s.model_dump() for s in skills],
        "mastered_skills": mastered_skills,
        "skills_needing_improvement": skills_to_improve,
        "system_recommendation": rec_text,
        "personal_challenge": personal_challenge,
        "comparison_pairs": comparison_pairs,
    }


def _build_comparison_pairs(drawings: list[DrawingResponse]) -> list[dict]:
    pairs: list[dict] = []
    by_id = {d.drawing_id: d for d in drawings}
    for d in drawings:
        if d.parent_drawing_id and d.parent_drawing_id in by_id:
            parent = by_id[d.parent_drawing_id]
            pairs.append(
                {
                    "type": "revision",
                    "label_he": f"השוואת תיקון ({d.lesson_id or 'תרגיל'}): ניסיון {parent.attempt_number} מול ניסיון {d.attempt_number}",
                    "earlier": parent.model_dump(),
                    "later": d.model_dump(),
                }
            )
    if not pairs and len(drawings) >= 2:
        earliest = drawings[-1]
        latest = drawings[0]
        if earliest.drawing_id != latest.drawing_id:
            pairs.append(
                {
                    "type": "timeline",
                    "label_he": "השוואת התקדמות: ציור אבחון ראשוני מול ציור אחרון",
                    "earlier": earliest.model_dump(),
                    "later": latest.model_dump(),
                }
            )
    return pairs


@router.post("/students/{student_id}/lesson-decision")
def record_lesson_decision(
    student_id: str,
    request: LessonDecisionRequest,
    db: Session = Depends(get_db),
) -> dict:
    student = db.get(models.Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")

    lesson_meta = get_lesson(request.lesson_id) or {"week_number": student.current_week or 1, "day_number": 1}
    progress = db.scalar(
        select(models.StudentLessonProgress).where(
            models.StudentLessonProgress.student_id == student_id,
            models.StudentLessonProgress.lesson_id == request.lesson_id,
        )
    )
    if progress is None:
        progress = models.StudentLessonProgress(
            id=f"lp_{uuid4().hex}",
            student_id=student_id,
            lesson_id=request.lesson_id,
            week_number=int(lesson_meta.get("week_number", 1)),
            day_number=int(lesson_meta.get("day_number", 1)),
            status="in_progress",
            current_stage="warmup",
            attempts_count=0,
            best_rubric_level=0,
        )
        db.add(progress)

    teacher_recommendation = progress.teacher_decision or (
        "advance" if (progress.best_rubric_level or 0) >= 2 and (progress.attempts_count or 0) >= 2 else "practice_more"
    )

    if request.action in {"advance", "manual_override"}:
        is_override = request.action == "manual_override" or teacher_recommendation != "advance"
        progress.status = "manual_override" if is_override else "completed"
        progress.manual_override_used = is_override
        next_lesson_id = request.target_lesson_id or get_next_lesson_id(request.lesson_id)
        next_meta = get_lesson(next_lesson_id) or lesson_meta
        student.current_lesson_id = next_lesson_id
        student.current_week = int(next_meta.get("week_number", student.current_week or 1))
        message_he = (
            f"בוצע מעבר ידני לשיעור {next_lesson_id} (המלצת המורה הייתה: {'המשך תרגול לחיזוק השליטה' if teacher_recommendation != 'advance' else 'התקדמות'})."
            if is_override
            else f"כל הכבוד! השלמת את שיעור {request.lesson_id} ועברת לשיעור {next_lesson_id}."
        )
    elif request.action == "alternative_explanation":
        progress.status = "needs_practice"
        progress.current_stage = "demo"
        lesson_obj = get_lesson(request.lesson_id) or {}
        message_he = lesson_obj.get(
            "alternative_explanation",
            "הופעלה שיטת הסבר חלופית ופשוטה יותר: פרק את הצורה לציר אמצע ו-4 נקודות קצה לפני מתיחת הקווים.",
        )
    else:
        progress.status = "needs_practice"
        progress.current_stage = "practice"
        message_he = f"נשארנו בשיעור {request.lesson_id} לתרגול נוסף ושיפור השליטה."

    db.commit()
    return {
        "student_id": student.id,
        "current_week": student.current_week,
        "current_lesson_id": student.current_lesson_id,
        "action_applied": request.action,
        "teacher_recommendation": teacher_recommendation,
        "manual_override_used": progress.manual_override_used,
        "message_he": message_he,
    }


@router.post("/students/{student_id}/mode")
def update_learning_mode(
    student_id: str,
    request: LearningModeRequest,
    db: Session = Depends(get_db),
) -> dict:
    student = db.get(models.Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    if request.learning_mode not in {"guided", "free_practice", "personal_challenge"}:
        raise HTTPException(status_code=400, detail="invalid_learning_mode")
    student.learning_mode = request.learning_mode
    if request.selected_lesson_id and get_lesson(request.selected_lesson_id):
        lesson_meta = get_lesson(request.selected_lesson_id)
        student.current_lesson_id = request.selected_lesson_id
        student.current_week = int(lesson_meta["week_number"])
    db.commit()
    return {
        "student_id": student.id,
        "learning_mode": student.learning_mode,
        "current_week": student.current_week,
        "current_lesson_id": student.current_lesson_id,
    }


@router.post(
    "/internal/agents/assessment/execute",
    response_model=AgentResponse[AssessmentOutput],
)
async def execute_assessment_agent(request: AgentRequest[AssessmentInput]):
    return await AssessmentAgent(get_model_provider()).execute(request)


@router.post(
    "/internal/agents/teaching/execute",
    response_model=AgentResponse[TeachingOutput],
)
async def execute_teaching_agent(request: AgentRequest[TeachingInput]):
    return await TeachingAgent(get_model_provider()).execute(request)
