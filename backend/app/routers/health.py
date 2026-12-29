"""Public liveness and configuration status router (GET /health)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from app.config import Settings
from app.models import HealthResponse
from app.store import MemoryStore

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(
    request: Request,
    probe: bool = Query(default=False, description="Optional browser screenshot probe (Phase 4)."),
) -> HealthResponse:
    """Return honest backend liveness and configuration flags (no secrets)."""
    settings: Settings = request.app.state.settings
    store: MemoryStore = request.app.state.store
    # Playwright browser automation is scheduled for Phase 4; probe remains honest (null).
    _ = probe
    return HealthResponse(
        status="ok",
        browser_ready=False,
        screenshot_ok=None,
        gemma_model=settings.gemma_model,
        gemma_configured=bool(settings.gemini_api_key),
        code_enabled=bool(settings.access_code),
        allow_local=settings.allow_local,
        busy=store.is_busy(),
    )
