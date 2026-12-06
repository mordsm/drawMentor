from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from drawmentor.config import get_settings
from drawmentor.db import models


class SlidingWindowLimiter:
    """In-process sliding-window rate limiter (60-second window)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, *, window_seconds: float = 60.0) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowLimiter()


def enforce_rate_limit(*, bucket_key: str, is_ai_endpoint: bool = False) -> None:
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return
    limit = settings.rate_limit_ai_calls_per_minute if is_ai_endpoint else settings.rate_limit_requests_per_minute
    scope = f"ai:{bucket_key}" if is_ai_endpoint else f"api:{bucket_key}"
    allowed, retry_after = rate_limiter.check(scope, max(1, limit))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="rate_limit_exceeded",
            headers={"Retry-After": str(retry_after)},
        )


def get_daily_ai_spend_usd(db: Session, *, student_id: str | None = None) -> float:
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    stmt = select(func.coalesce(func.sum(models.ApiUsageLog.estimated_cost_usd), 0.0)).where(
        models.ApiUsageLog.created_at >= start_of_day
    )
    if student_id:
        stmt = stmt.where(models.ApiUsageLog.student_id == student_id)
    val = db.scalar(stmt)
    return float(val or 0.0)


def enforce_daily_ai_budget(
    db: Session,
    *,
    student_id: str | None,
    estimated_call_cost_usd: float,
    is_mock: bool,
) -> float:
    """Enforce daily per-student AI spend guardrail. Never falls back silently to Mock."""
    if is_mock or estimated_call_cost_usd <= 0.0:
        return 0.0
    settings = get_settings()
    budget = float(settings.daily_ai_budget_usd)
    if budget <= 0.0:
        return 0.0
    spent_today = get_daily_ai_spend_usd(db, student_id=student_id)
    if spent_today + estimated_call_cost_usd > budget:
        raise HTTPException(
            status_code=429,
            detail=(
                f"daily_ai_budget_exceeded: spent=${spent_today:.4f}, "
                f"budget=${budget:.2f}. No silent mock fallback is performed."
            ),
        )
    return spent_today


def record_api_usage(
    db: Session,
    *,
    student_id: str | None,
    endpoint: str,
    model_provider: str,
    model_name: str | None,
    estimated_cost_usd: float,
    latency_ms: float,
    status_code: int = 200,
) -> models.ApiUsageLog:
    row = models.ApiUsageLog(
        id=f"use_{uuid4().hex[:14]}",
        student_id=student_id,
        endpoint=endpoint,
        model_provider=model_provider,
        model_name=model_name,
        estimated_cost_usd=max(0.0, float(estimated_cost_usd)),
        latency_ms=max(0.0, float(latency_ms)),
        status_code=int(status_code),
    )
    db.add(row)
    db.commit()
    return row


def get_usage_metrics(db: Session, *, student_id: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    stmt = select(models.ApiUsageLog).where(models.ApiUsageLog.created_at >= start_of_day)
    if student_id:
        stmt = stmt.where(models.ApiUsageLog.student_id == student_id)
    rows = db.scalars(stmt).all()
    total_cost = sum(r.estimated_cost_usd for r in rows)
    avg_latency = (sum(r.latency_ms for r in rows) / len(rows)) if rows else 0.0
    openai_calls = sum(1 for r in rows if r.model_provider == "openai")
    mock_calls = sum(1 for r in rows if r.model_provider == "mock")
    return {
        "date_utc": start_of_day.date().isoformat(),
        "student_scope": student_id or "all",
        "total_logged_calls_today": len(rows),
        "openai_calls_today": openai_calls,
        "mock_calls_today": mock_calls,
        "daily_spend_usd": round(total_cost, 5),
        "daily_budget_usd": round(settings.daily_ai_budget_usd, 2),
        "remaining_budget_usd": round(max(0.0, settings.daily_ai_budget_usd - total_cost), 5),
        "avg_latency_ms": round(avg_latency, 1),
    }
