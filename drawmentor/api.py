from __future__ import annotations

import json
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from drawmentor.db import models
from drawmentor.db.session import get_db
from drawmentor.dependencies import get_image_storage, get_model_provider
from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.contracts import AgentRequest, AgentResponse
from drawmentor.repositories import StudentRepository
from drawmentor.schemas.assessment import AssessmentInput, AssessmentOutput
from drawmentor.schemas.api import (
    CreateStudentRequest,
    DrawingResponse,
    FeedbackHistoryItem,
    FeedbackRequest,
    FeedbackResponse,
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
def health() -> dict[str, str]:
    return {"status": "ok", "service": "drawmentor"}


@router.post("/students", response_model=StudentResponse)
def create_student(request: CreateStudentRequest, db: Session = Depends(get_db)) -> StudentResponse:
    student = StudentRepository(db).create_or_update(
        student_id=request.student_id,
        display_name=request.display_name,
        experience_level=request.experience_level,
        preferred_feedback_length=request.preferred_feedback_length,
        preferred_tone=request.preferred_tone,
        learning_goals=request.learning_goals,
        preferences=request.preferences,
        privacy_consent=request.privacy_consent,
    )
    return _student_response(student)


@router.get("/students/{student_id}", response_model=StudentResponse)
def get_student(student_id: str, db: Session = Depends(get_db)) -> StudentResponse:
    student = StudentRepository(db).get(student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="student_not_found")
    return _student_response(student)


@router.patch("/students/{student_id}", response_model=StudentResponse)
def update_student(student_id: str, request: UpdateStudentRequest, db: Session = Depends(get_db)) -> StudentResponse:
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
    )


@router.post("/drawings", response_model=DrawingResponse)
async def upload_drawing(
    student_id: str = Form(...),
    task_description: str = Form(...),
    student_intent: str | None = Form(None),
    medium: str = Form("pencil"),
    preprocessing_metadata: str | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    storage: ImageStorageService = Depends(get_image_storage),
) -> DrawingResponse:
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
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return DrawingResponse(
        drawing_id=row.id,
        student_id=row.student_id,
        storage_url=row.storage_url,
        mime_type=row.mime_type,
        task_description=row.task_description,
        student_intent=row.student_intent,
        medium=row.medium,
        preprocessing_metadata=row.metadata_json,
    )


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
    return [
        DrawingResponse(
            drawing_id=row.id,
            student_id=row.student_id,
            storage_url=row.storage_url,
            mime_type=row.mime_type,
            task_description=row.task_description,
            student_intent=row.student_intent,
            medium=row.medium,
            preprocessing_metadata=row.metadata_json,
        )
        for row in rows
    ]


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
async def request_feedback(request: FeedbackRequest, db: Session = Depends(get_db)) -> FeedbackResponse:
    try:
        provider = get_model_provider()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    workflow = DrawingFeedbackWorkflow(
        db=db,
        assessment_agent=AssessmentAgent(provider),
        teaching_agent=TeachingAgent(provider),
    )
    try:
        return await workflow.run(request)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/students/{student_id}/feedback", response_model=list[FeedbackHistoryItem])
def list_student_feedback(
    student_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[FeedbackHistoryItem]:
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
) -> list[SkillProgressItem]:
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
        progress.append(
            SkillProgressItem(
                skill_id=skill_id,
                observation_count=int(count),
                latest_score=latest.score,
                latest_confidence=latest.confidence,
                average_score=round(float(average_score), 3),
            )
        )
    return progress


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
