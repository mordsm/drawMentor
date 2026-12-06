from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from drawmentor.api import router
from drawmentor.api_tutor import tutor_router
from drawmentor.config import get_settings
from drawmentor.db.session import init_db


def create_app(*, initialize_database: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if initialize_database:
            init_db()
        yield

    app = FastAPI(
        title="drawMentor",
        version="0.1.0",
        description="MVP two-agent drawing tutor.",
        lifespan=lifespan,
    )

    app.include_router(router)
    app.include_router(tutor_router)
    settings = get_settings()
    settings.image_storage_path.mkdir(parents=True, exist_ok=True)
    web_root = Path(__file__).parent / "web"
    app.mount("/static", StaticFiles(directory=web_root), name="static")
    app.mount(
        settings.public_storage_base_url,
        StaticFiles(directory=settings.image_storage_path),
        name="images",
    )
    app.mount("/", StaticFiles(directory=web_root, html=True), name="web")
    return app


app = create_app()
