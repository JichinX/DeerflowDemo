from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient

from main import app, runtime


def _clear_model_env(monkeypatch) -> None:
    monkeypatch.delenv("deepseek_api_key", raising=False)


def _configure_dummy_env(monkeypatch) -> None:
    monkeypatch.setenv("deepseek_api_key", "test-key")


def test_root_describes_harness_endpoints() -> None:
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert response.json()["agent"] == "deerflow-harness"
    assert response.json()["endpoints"]["stream"] == "POST /api/chat/stream"


def test_health_degrades_without_model_configuration(monkeypatch) -> None:
    _clear_model_env(monkeypatch)
    monkeypatch.setattr(runtime, "_client", None)

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["configured"] is False


def test_uppercase_deepseek_api_key_is_not_used(monkeypatch) -> None:
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "uppercase-key-must-not-be-used")
    monkeypatch.setattr(runtime, "_client", None)

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["configured"] is False


def test_chat_returns_actionable_503_without_model_configuration(monkeypatch) -> None:
    _clear_model_env(monkeypatch)
    monkeypatch.setattr(runtime, "_client", None)

    response = TestClient(app).post("/api/chat", json={"message": "hello"})

    assert response.status_code == 503
    assert "DeerFlow harness is not configured" in response.json()["detail"]


def test_chat_uses_thread_id_and_delegates_to_harness_client(monkeypatch) -> None:
    _configure_dummy_env(monkeypatch)

    class FakeClient:
        def chat(self, message: str, *, thread_id: str) -> str:
            return f"{message}:{thread_id}"

    monkeypatch.setattr(runtime, "_client", FakeClient())

    response = TestClient(app).post(
        "/api/chat",
        json={"message": "hello", "thread_id": "thread-1"},
    )

    assert response.status_code == 200
    assert response.json() == {"thread_id": "thread-1", "message": "hello:thread-1"}


def test_stream_emits_thread_and_harness_events(monkeypatch) -> None:
    _configure_dummy_env(monkeypatch)

    class FakeClient:
        def stream(self, message: str, *, thread_id: str):
            yield SimpleNamespace(type="messages-tuple", data={"type": "ai", "content": message})
            yield SimpleNamespace(type="end", data={"usage": {"total_tokens": 2}})

    monkeypatch.setattr(runtime, "_client", FakeClient())

    response = TestClient(app).post(
        "/api/chat/stream",
        json={"message": "hello", "thread_id": "thread-2"},
    )

    assert response.status_code == 200
    assert "event: thread" in response.text
    assert "event: messages-tuple" in response.text
    assert "event: end" in response.text
    assert '"thread_id": "thread-2"' in response.text
