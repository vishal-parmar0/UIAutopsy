"""Public liveness and browser screenshot probe router (GET /health)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Query, Request

from app.browser.run import BrowserError, BrowserManager
from app.config import Settings
from app.errors import ApiErrorException
from app.models import HealthResponse
from app.store import MemoryStore

logger = logging.getLogger("uiautopsy")
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(
    request: Request,
    probe: bool = Query(
        default=False,
        description="Run a local Chromium screenshot probe without external navigation.",
    ),
) -> HealthResponse:
    """Return honest backend liveness, configuration flags, and optional browser probe."""
    settings: Settings = request.app.state.settings
    store: MemoryStore = request.app.state.store
    browser: BrowserManager = request.app.state.browser
    browser_ready = browser.is_ready
    screenshot_ok: bool | None = None

    if probe:
        if not browser_ready:
            raise ApiErrorException(
                503,
                "browser_unavailable",
                "Browser runtime is not ready.",
            )
        try:
            png_bytes = await browser.take_health_screenshot()
            screenshot_ok = len(png_bytes) > 0
        except BrowserError as exc:
            logger.error("Health probe failed (%s)", exc.code)
            raise ApiErrorException(503, exc.code, exc.message) from exc

    return HealthResponse(
        status="ok",
        browser_ready=browser_ready,
        screenshot_ok=screenshot_ok,
        gemma_model=settings.gemma_model,
        gemma_configured=bool(settings.gemini_api_key),
        code_enabled=bool(settings.access_code),
        allow_local=settings.allow_local,
        busy=store.is_busy(),
    )
