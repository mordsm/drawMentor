from __future__ import annotations

from typing import Any, Generic, Protocol, TypeVar

from pydantic import BaseModel, Field

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)


class AgentContext(BaseModel):
    request_id: str
    trace_id: str
    student_id: str
    session_id: str
    schema_version: str = "1.0"
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentRequest(BaseModel, Generic[InputT]):
    context: AgentContext
    payload: InputT


class AgentResponse(BaseModel, Generic[OutputT]):
    agent_name: str
    status: str
    payload: OutputT | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)


class Agent(Protocol, Generic[InputT, OutputT]):
    async def execute(self, request: AgentRequest[InputT]) -> AgentResponse[OutputT]:
        ...
