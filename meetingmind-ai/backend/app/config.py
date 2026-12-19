"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    """Centralized runtime settings. Secrets are never exposed to the frontend."""

    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "MeetingMind AI")
        self.environment: str = os.getenv("ENVIRONMENT", "development")
        self.debug: bool = _parse_bool(os.getenv("DEBUG"), True)

        # Database
        default_db = f"sqlite:///{(BASE_DIR / 'meetingmind.db').as_posix()}"
        self.database_url: str = os.getenv("DATABASE_URL", default_db)

        # CORS
        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://127.0.0.1:8000,http://localhost:8000,null",
        )
        self.cors_origins: List[str] = [
            o.strip() for o in raw_origins.split(",") if o.strip()
        ]

        # Groq LLM
        self.groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
        self.groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()

        # Hindsight Long-Term Memory
        self.hindsight_api_url: str = os.getenv(
            "HINDSIGHT_API_URL", "https://api.hindsight.vectorize.io"
        ).strip().rstrip("/")
        self.hindsight_api_key: str = os.getenv("HINDSIGHT_API_KEY", "").strip()
        self.hindsight_bank_prefix: str = os.getenv(
            "HINDSIGHT_BANK_PREFIX", "meetingmind"
        ).strip()
        # Allow explicit disable, or local self-hosted URL without API key
        self.hindsight_enabled_flag: str = os.getenv("HINDSIGHT_ENABLED", "auto").strip().lower()
        self.hindsight_timeout: float = float(os.getenv("HINDSIGHT_TIMEOUT_SECONDS", "25"))

        # Upload limits
        self.max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024

    def reload(self) -> None:
        load_dotenv(BASE_DIR / ".env", override=True)
        self.__init__()

    @property
    def is_groq_configured(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def is_hindsight_local(self) -> bool:
        url = self.hindsight_api_url.lower()
        return any(host in url for host in ("localhost", "127.0.0.1", "0.0.0.0", "host.docker.internal"))

    @property
    def is_hindsight_configured(self) -> bool:
        if self.hindsight_enabled_flag in {"0", "false", "no", "off"}:
            return False
        if not self.hindsight_api_url:
            return False
        if self.hindsight_api_key:
            return True
        # Self-hosted Hindsight instances can run without an API key
        return self.is_hindsight_local

    def contact_bank_id(self, contact_id: int) -> str:
        return f"{self.hindsight_bank_prefix}-contact-{contact_id}"

    @property
    def preferences_bank_id(self) -> str:
        return f"{self.hindsight_bank_prefix}-user-preferences"


@lru_cache
def get_settings() -> Settings:
    return Settings()
