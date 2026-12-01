from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse

from app.runtime import AgentConfigurationError, HarnessRuntime, new_thread_id, redact_secret
from app.schemas import ChatRequest, ChatResponse, HealthResponse, ThreadId, ThreadResponse
from app.settings import RuntimeSettings


runtime = HarnessRuntime(RuntimeSettings.from_env())


@asynccontextmanager
async def lifespan(_app: FastAPI) -> Iterator[None]:
    yield
    runtime.close()


app = FastAPI(
    title="DeerFlow Harness Agent",
    description="Embedded DeerFlow 2 harness exposed through synchronous chat and SSE endpoints.",
    version="0.1.0",
    lifespan=lifespan,
)


def _configuration_http_error(exc: AgentConfigurationError) -> HTTPException:
    return HTTPException(status_code=503, detail=redact_secret(str(exc)))


def _agent_http_error(exc: Exception) -> HTTPException:
    detail = redact_secret(f"{type(exc).__name__}: {exc}")
    return HTTPException(status_code=502, detail=detail[:1000])


def _validate_message_size(message: str) -> None:
    if len(message) > runtime.settings.max_message_chars:
        raise HTTPException(
            status_code=422,
            detail=f"message exceeds HARNESS_MAX_MESSAGE_CHARS={runtime.settings.max_message_chars}",
        )


def _sse(event_type: str, data: dict[str, Any]) -> str:
    payload = jsonable_encoder(data, custom_encoder={Exception: str})
    return f"event: {event_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "agent": "deerflow-harness",
        "endpoints": {
            "health": "/health",
            "create_thread": "POST /api/threads",
            "chat": "POST /api/chat",
            "stream": "POST /api/chat/stream",
            "history": "GET /api/threads/{thread_id}",
            "threads": "GET /api/threads",
            "docs": "/docs",
        },
    }


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    status = runtime.public_status()
    return HealthResponse(
        status="ok" if status["configured"] else "degraded",
        agent="deerflow-harness",
        **status,
    )


@app.post("/api/threads", response_model=ThreadResponse)
def create_thread() -> ThreadResponse:
    return ThreadResponse(thread_id=new_thread_id())


@app.get("/api/threads")
def list_threads(limit: int = Query(default=10, ge=1, le=100)) -> dict[str, Any]:
    try:
        return runtime.list_threads(limit)
    except AgentConfigurationError as exc:
        raise _configuration_http_error(exc) from exc
    except Exception as exc:
        raise _agent_http_error(exc) from exc


@app.get("/api/threads/{thread_id}")
def get_thread(thread_id: ThreadId) -> dict[str, Any]:
    try:
        return runtime.get_thread(thread_id)
    except AgentConfigurationError as exc:
        raise _configuration_http_error(exc) from exc
    except Exception as exc:
        raise _agent_http_error(exc) from exc


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    _validate_message_size(request.message)
    thread_id = request.thread_id or new_thread_id()
    try:
        answer = runtime.chat(request.message, thread_id)
    except AgentConfigurationError as exc:
        raise _configuration_http_error(exc) from exc
    except Exception as exc:
        raise _agent_http_error(exc) from exc
    return ChatResponse(thread_id=thread_id, message=answer)


@app.post("/api/chat/stream")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    _validate_message_size(request.message)
    thread_id = request.thread_id or new_thread_id()
    try:
        runtime.require_client()
    except AgentConfigurationError as exc:
        raise _configuration_http_error(exc) from exc
    except Exception as exc:
        raise _agent_http_error(exc) from exc

    def event_generator() -> Iterator[str]:
        yield _sse("thread", {"thread_id": thread_id})
        try:
            for event in runtime.stream(request.message, thread_id):
                yield _sse(event.type, event.data)
        except Exception as exc:
            yield _sse(
                "error",
                {
                    "type": type(exc).__name__,
                    "message": redact_secret(str(exc))[:1000],
                },
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
