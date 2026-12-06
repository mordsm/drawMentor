from __future__ import annotations

import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from drawmentor.config import get_settings
from drawmentor.db import models
from drawmentor.db.session import get_db
from drawmentor.dependencies import get_model_provider
from drawmentor.rate_limit import get_usage_metrics
from drawmentor.repositories import StudentRepository
from drawmentor.security import (
    AuthPrincipal,
    create_access_token,
    enforce_student_access,
    get_current_principal,
    hash_password,
    verify_password,
)

auth_router = APIRouter()
_APP_STARTED_AT = time.time()


class RegisterRequest(BaseModel):
    email: str = Field(min_length=4, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = None
    experience_level: str = "beginner"
    student_id: str | None = None


class LoginRequest(BaseModel):
    email: str
    password: str


@auth_router.post("/auth/register")
def register_account(request: RegisterRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    email_norm = request.email.strip().lower()
    if "@" not in email_norm:
        raise HTTPException(status_code=400, detail="invalid_email")
    existing = db.scalar(select(models.UserAccount).where(models.UserAccount.email == email_norm))
    if existing is not None:
        raise HTTPException(status_code=409, detail="email_already_registered")

    student_id = (request.student_id or f"student_{uuid4().hex[:10]}").strip()
    StudentRepository(db).create_or_update(
        student_id=student_id,
        display_name=request.display_name or email_norm.split("@")[0],
        experience_level=request.experience_level,
        preferred_feedback_length="brief",
        preferred_tone="encouraging",
    )

    user = models.UserAccount(
        id=f"usr_{uuid4().hex[:12]}",
        email=email_norm,
        password_hash=hash_password(request.password),
        student_id=student_id,
        role="student",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user_id=user.id, student_id=user.student_id, role=user.role)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "email": user.email,
        "student_id": user.student_id,
        "role": user.role,
    }


@auth_router.post("/auth/login")
def login_account(request: LoginRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    email_norm = request.email.strip().lower()
    user = db.scalar(select(models.UserAccount).where(models.UserAccount.email == email_norm))
    if user is None or not user.is_active or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="invalid_credentials")

    token = create_access_token(user_id=user.id, student_id=user.student_id, role=user.role)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "email": user.email,
        "student_id": user.student_id,
        "role": user.role,
    }


@auth_router.get("/auth/me")
def get_me(
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    if not principal.authenticated:
        return {
            "authenticated": False,
            "auth_mode": settings.effective_auth_mode,
            "role": principal.role,
            "student_id": principal.student_id,
        }
    user = db.get(models.UserAccount, principal.user_id)
    return {
        "authenticated": True,
        "auth_mode": settings.effective_auth_mode,
        "user_id": principal.user_id,
        "email": user.email if user else None,
        "student_id": principal.student_id,
        "role": principal.role,
    }


@auth_router.get("/drawings/{drawing_id}/image")
def get_protected_drawing_image(
    drawing_id: str,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> FileResponse:
    """Tenant-isolated image download endpoint (replaces open static /images mount in production)."""
    drawing = db.get(models.Drawing, drawing_id)
    if drawing is None:
        raise HTTPException(status_code=404, detail="drawing_not_found")
    enforce_student_access(drawing.student_id, principal)

    path = Path(drawing.image_path)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="image_file_missing")
    return FileResponse(path=path, media_type=drawing.mime_type)


@auth_router.get("/metrics")
def production_metrics(
    db: Session = Depends(get_db),
    provider=Depends(get_model_provider),
    principal: AuthPrincipal = Depends(get_current_principal),
) -> dict[str, Any]:
    settings = get_settings()
    is_mock = bool(getattr(provider, "is_mock", False))
    scope_student = principal.student_id if (principal.authenticated and principal.role != "admin") else None
    usage = get_usage_metrics(db, student_id=scope_student)
    return {
        "service": "drawmentor",
        "uptime_seconds": round(time.time() - _APP_STARTED_AT, 1),
        "production_mode": settings.production_mode,
        "auth_mode": settings.effective_auth_mode,
        "tls_verify_enabled": bool(settings.effective_tls_verify),
        "public_images_mount_enabled": settings.effective_public_images_mount,
        "rate_limit_enabled": settings.rate_limit_enabled,
        "model_provider": "mock" if is_mock else "openai",
        "is_mock": is_mock,
        "production_config_issues": settings.validate_production_config(),
        "usage": usage,
    }
