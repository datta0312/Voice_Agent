"""Configuration loader for English Speaking Coach.

Loads secrets from .env without ever logging, printing, or exposing key values.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

# Load .env on import (override=False so explicit env vars in tests take precedence)
load_dotenv(dotenv_path=ENV_PATH, override=False)


@dataclass(frozen=True)
class Settings:
    speech_key: str
    speech_region: str
    anthropic_api_key: str
    anthropic_api_key_fallback: str
    groq_api_key: str
    claude_model: str = "claude-haiku-5-5"
    groq_model: str = "openai/gpt-oss-120b"
    db_path: Path = BASE_DIR / "coach_history.db"
    tmp_audio_dir: Path = BASE_DIR / "tmp_audio"

    def secret_values(self) -> list[str]:
        """Return non-empty secret strings for redaction checks."""
        return [
            v
            for v in (
                self.speech_key,
                self.anthropic_api_key,
                self.anthropic_api_key_fallback,
                self.groq_api_key,
            )
            if v
        ]

    def public_status(self) -> dict:
        """Safe status payload for the frontend (never includes any keys)."""
        has_anthropic = bool(self.anthropic_api_key) or (
            bool(self.anthropic_api_key_fallback)
            and not self.anthropic_api_key_fallback.startswith("gsk_")
        )
        has_groq = bool(self.groq_api_key) or (
            bool(self.anthropic_api_key_fallback)
            and self.anthropic_api_key_fallback.startswith("gsk_")
        )
        return {
            "speech_configured": bool(self.speech_key and self.speech_region),
            "speech_region": self.speech_region or "eastasia",
            "anthropic_configured": has_anthropic,
            "groq_configured": has_groq,
            "grammar_configured": has_anthropic or has_groq,
            "claude_model": self.claude_model,
            "groq_model": self.groq_model,
        }


def get_settings() -> Settings:
    """Read current settings from environment (reloads .env if present)."""
    if ENV_PATH.exists():
        load_dotenv(dotenv_path=ENV_PATH, override=False)
    return Settings(
        speech_key=os.getenv("SPEECH_KEY", "").strip(),
        speech_region=os.getenv("SPEECH_REGION", "eastasia").strip() or "eastasia",
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
        anthropic_api_key_fallback=os.getenv("ANTHROPIC_API_KEY_FALLBACK", "").strip(),
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        claude_model=os.getenv("CLAUDE_MODEL", "claude-haiku-5-5").strip()
        or "claude-haiku-5-5",
        groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
        or "openai/gpt-oss-120b",
        db_path=Path(os.getenv("COACH_DB_PATH", str(BASE_DIR / "coach_history.db"))),
        tmp_audio_dir=BASE_DIR / "tmp_audio",
    )


def redact_secrets(text: str, settings: Settings | None = None) -> str:
    """Ensure no API key ever leaks into error messages or logs."""
    if not text:
        return text
    cfg = settings or get_settings()
    cleaned = str(text)
    for secret in cfg.secret_values():
        if secret and secret in cleaned:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned
