from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


ThreadId = Annotated[
    str,
    StringConstraints(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$"),
]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    thread_id: ThreadId | None = None


class ChatResponse(BaseModel):
    thread_id: ThreadId
    message: str


class ThreadResponse(BaseModel):
    thread_id: ThreadId


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    agent: str
    configured: bool
    model_profile: str
    model: str
    base_url: str
    plan_mode: bool
    subagents_enabled: bool
