from __future__ import annotations

from sqlalchemy.orm import Session

from drawmentor.agents.assessment import AssessmentAgent
from drawmentor.config import get_settings
from drawmentor.agents.teaching import TeachingAgent
from drawmentor.db.session import get_db
from drawmentor.model_provider import MockModelProvider, ModelProvider, OpenAIModelProvider
from drawmentor.services.image_storage import ImageStorageService, LocalImageStorageService
from drawmentor.workflow import DrawingFeedbackWorkflow


def get_model_provider() -> ModelProvider:
    settings = get_settings()
    if settings.model_provider.lower() == "openai":
        return OpenAIModelProvider(model=settings.openai_model)
    return MockModelProvider()


def get_image_storage() -> ImageStorageService:
    return LocalImageStorageService()


def get_workflow(db: Session) -> DrawingFeedbackWorkflow:
    provider = get_model_provider()
    return DrawingFeedbackWorkflow(
        db=db,
        assessment_agent=AssessmentAgent(provider),
        teaching_agent=TeachingAgent(provider),
    )


__all__ = ["get_db", "get_image_storage", "get_model_provider", "get_workflow"]
