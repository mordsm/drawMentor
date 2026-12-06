from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from drawmentor.api import router
from drawmentor.api_auth import auth_router
from drawmentor.api_tutor import tutor_router
from drawmentor.config import get_settings
from drawmentor.db.session import init_db
from drawmentor.rate_limit import rate_limiter

logger = logging.getLogger("drawmentor.http")


def create_app(*, initialize_database: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        settings = get_settings()
        prod_issues = settings.validate_production_config()
        if prod_issues:
            raise RuntimeError(f"Invalid production configuration: {'; '.join(prod_issues)}")
        if initialize_database:
            init_db()
        yield

    app = FastAPI(
        title="drawMentor",
        version="1.0.0",
        description="Personal drawing tutor with Skill Graph, Decision Engine, SVG demos, and 3-Level Real-Time Coaching.",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def observability_and_rate_limit_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-Id") or f"req_{uuid4().hex[:12]}"
        t0 = time.perf_counter()
        settings = get_settings()
        path = request.url.path

        # Apply general rate limit to API paths (excluding static assets & health probes)
        if (
            settings.rate_limit_enabled
            and not path.startswith("/static")
            and not path.startswith("/images")
            and path not in ("/", "/health", "/students.html")
        ):
            client_ip = request.client.host if request.client else "unknown"
            allowed, retry_after = rate_limiter.check(
                f"http:{client_ip}",
                max(1, settings.rate_limit_requests_per_minute),
            )
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "rate_limit_exceeded", "request_id": request_id},
                    headers={"Retry-After": str(retry_after), "X-Request-Id": request_id},
                )

        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        response.headers["X-Request-Id"] = request_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        if not path.startswith("/static"):
            logger.info(
                json.dumps(
                    {
                        "event": "http_request",
                        "request_id": request_id,
                        "method": request.method,
                        "path": path,
                        "status_code": response.status_code,
                        "latency_ms": elapsed_ms,
                    }
                )
            )
        return response

    app.include_router(auth_router)
    app.include_router(router)
    app.include_router(tutor_router)

    settings = get_settings()
    settings.image_storage_path.mkdir(parents=True, exist_ok=True)
    web_root = Path(__file__).parent / "web"
    app.mount("/static", StaticFiles(directory=web_root), name="static")
    if settings.effective_public_images_mount:
        app.mount(
            settings.public_storage_base_url,
            StaticFiles(directory=settings.image_storage_path),
            name="images",
        )
    app.mount("/", StaticFiles(directory=web_root, html=True), name="web")
    return app


app = create_app()
