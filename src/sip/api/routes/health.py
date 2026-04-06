from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter

from sip.core.settings import get_settings

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health() -> dict[str, str | bool]:
    settings = get_settings()
    return {
        "status": "ok",
        "timestamp": datetime.now(UTC).isoformat(),
        "environment": settings.app_env,
        "ollama_enabled": settings.ollama_enabled,
    }
