from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class RuntimeSettings:
    config_path: Path
    model_profile: str
    thinking_enabled: bool
    plan_mode: bool
    subagent_enabled: bool
    max_message_chars: int

    @classmethod
    def from_env(cls) -> RuntimeSettings:
        load_dotenv(PROJECT_ROOT / ".env", override=False)
        return cls(
            config_path=Path(os.getenv("HARNESS_CONFIG_PATH", PROJECT_ROOT / "config.yaml")).expanduser().resolve(),
            model_profile=os.getenv("HARNESS_MODEL_PROFILE", "default"),
            thinking_enabled=_env_bool("HARNESS_THINKING_ENABLED", False),
            plan_mode=_env_bool("HARNESS_PLAN_MODE", True),
            subagent_enabled=_env_bool("HARNESS_SUBAGENT_ENABLED", True),
            max_message_chars=int(os.getenv("HARNESS_MAX_MESSAGE_CHARS", "20000")),
        )
