"""Integration health, runtime credential configuration (never exposes secrets), and demo reset."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..config import BASE_DIR, get_settings
from ..database import get_db
from ..schemas import RuntimeSettingsUpdate
from ..seed import seed_demo_data
from ..services.groq_service import GroqService
from ..services.hindsight_service import HindsightService

router = APIRouter(prefix="/api/settings", tags=["Settings"])

ENV_PATH = BASE_DIR / ".env"


def _write_env_updates(updates: dict[str, str]) -> None:
    existing_lines: list[str] = []
    if ENV_PATH.exists():
        existing_lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    remaining = dict(updates)
    new_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in remaining:
                new_lines.append(f"{key}={remaining.pop(key)}")
                continue
        new_lines.append(line)

    for key, val in remaining.items():
        new_lines.append(f"{key}={val}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


@router.get("/status")
def get_settings_status():
    settings = get_settings()
    hs = HindsightService().health_check()
    groq = GroqService().health_check()
    return {
        "hindsight": hs,
        "groq": groq,
        "database": "sqlite",
        "secrets_masked": {
            "groq_api_key_set": bool(settings.groq_api_key),
            "hindsight_api_key_set": bool(settings.hindsight_api_key),
        },
        "env_file_exists": ENV_PATH.exists(),
    }


@router.post("/configure")
def configure_runtime(payload: RuntimeSettingsUpdate):
    updates: dict[str, str] = {}
    if payload.groq_api_key is not None and payload.groq_api_key.strip():
        updates["GROQ_API_KEY"] = payload.groq_api_key.strip()
    if payload.groq_model is not None and payload.groq_model.strip():
        updates["GROQ_MODEL"] = payload.groq_model.strip()
    if payload.hindsight_api_url is not None and payload.hindsight_api_url.strip():
        updates["HINDSIGHT_API_URL"] = payload.hindsight_api_url.strip().rstrip("/")
    if payload.hindsight_api_key is not None and payload.hindsight_api_key.strip():
        updates["HINDSIGHT_API_KEY"] = payload.hindsight_api_key.strip()
    if payload.hindsight_bank_prefix is not None and payload.hindsight_bank_prefix.strip():
        updates["HINDSIGHT_BANK_PREFIX"] = payload.hindsight_bank_prefix.strip()

    if updates:
        _write_env_updates(updates)
        # Apply to running process immediately
        import os
        for k, v in updates.items():
            os.environ[k] = v
        settings = get_settings()
        settings.reload()

    return get_settings_status()


@router.post("/reset-demo")
def reset_demo(db: Session = Depends(get_db)):
    return seed_demo_data(db, force=True)
