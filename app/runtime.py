from __future__ import annotations

import os
import threading
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from app.settings import PROJECT_ROOT, RuntimeSettings


_PLACEHOLDER_API_KEYS = {"", "replace-me", "your-api-key"}
_DEEPSEEK_MODEL = "deepseek-flash"
_DEEPSEEK_BASE_URL = "https://api.deepseek.com"


class AgentConfigurationError(RuntimeError):
    """Raised when the local model configuration is incomplete or invalid."""


class HarnessRuntime:
    """Owns the process-local DeerFlow client and its persistent checkpointer."""

    def __init__(self, settings: RuntimeSettings) -> None:
        self.settings = settings
        self._client: Any | None = None
        self._client_lock = threading.RLock()
        self._turn_lock = threading.RLock()

    def _load_environment(self) -> None:
        load_dotenv(PROJECT_ROOT / ".env", override=False)

    def _missing_model_settings(self) -> list[str]:
        self._load_environment()
        missing: list[str] = []
        api_key = os.getenv("deepseek_api_key", "").strip()
        if not api_key:
            missing.append("deepseek_api_key")
        elif api_key.lower() in _PLACEHOLDER_API_KEYS:
            missing.append("deepseek_api_key (placeholder value)")
        if not self.settings.config_path.is_file():
            missing.append(f"config file: {self.settings.config_path}")
        return missing

    @property
    def configured(self) -> bool:
        return not self._missing_model_settings()

    def require_client(self) -> Any:
        missing = self._missing_model_settings()
        if missing:
            detail = ", ".join(missing)
            raise AgentConfigurationError(
                f"DeerFlow harness is not configured. Set {detail} in .env or the process environment."
            )

        with self._client_lock:
            if self._client is not None:
                return self._client

            os.environ["DEER_FLOW_PROJECT_ROOT"] = str(PROJECT_ROOT)
            os.environ.setdefault("DEER_FLOW_HOME", str(PROJECT_ROOT / ".deer-flow"))

            from deerflow.client import DeerFlowClient
            from deerflow.config.app_config import reload_app_config
            from deerflow.runtime.checkpointer import get_checkpointer

            reload_app_config(str(self.settings.config_path))
            self._client = DeerFlowClient(
                config_path=str(self.settings.config_path),
                checkpointer=get_checkpointer(),
                model_name=self.settings.model_profile,
                thinking_enabled=self.settings.thinking_enabled,
                subagent_enabled=self.settings.subagent_enabled,
                plan_mode=self.settings.plan_mode,
                environment="development",
            )
            return self._client

    def chat(self, message: str, thread_id: str) -> str:
        client = self.require_client()
        with self._turn_lock:
            return client.chat(message, thread_id=thread_id)

    def stream(self, message: str, thread_id: str) -> Iterator[Any]:
        client = self.require_client()
        with self._turn_lock:
            yield from client.stream(message, thread_id=thread_id)

    def get_thread(self, thread_id: str) -> dict[str, Any]:
        client = self.require_client()
        return client.get_thread(thread_id)

    def list_threads(self, limit: int) -> dict[str, Any]:
        client = self.require_client()
        return client.list_threads(limit=limit)

    def public_status(self) -> dict[str, Any]:
        self._load_environment()
        return {
            "configured": self.configured,
            "model_profile": self.settings.model_profile,
            "model": _DEEPSEEK_MODEL,
            "base_url": _DEEPSEEK_BASE_URL,
            "plan_mode": self.settings.plan_mode,
            "subagents_enabled": self.settings.subagent_enabled,
        }

    def close(self) -> None:
        with self._client_lock:
            self._client = None
        try:
            from deerflow.runtime.checkpointer import reset_checkpointer

            reset_checkpointer()
        except ImportError:
            pass


def new_thread_id() -> str:
    return uuid.uuid4().hex


def redact_secret(value: str) -> str:
    secret = os.getenv("deepseek_api_key", "")
    if secret:
        return value.replace(secret, "[redacted]")
    return value
