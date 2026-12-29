"""UIAutopsy FastAPI application entry point (Phase 1 foundation)."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from app.config import Settings, load_settings

logger = logging.getLogger("uiautopsy")


class HealthResponse(BaseModel):
    """Contract matching docs/API_SPECIFICATION.md for GET /health."""

    status: str
    browser_ready: bool
    screenshot_ok: bool | None
    gemma_model: str
    gemma_configured: bool
    code_enabled: bool
    allow_local: bool
    busy: bool


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings if settings is not None else load_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = resolved_settings
        logger.info(
            "UIAutopsy backend foundation started (model=%s, allow_local=%s)",
            resolved_settings.gemma_model,
            resolved_settings.allow_local,
        )
        try:
            yield
        finally:
            logger.info("UIAutopsy backend foundation stopped")

    application = FastAPI(
        title="UIAutopsy API",
        version="0.1.0",
        description="Phase 1 foundation for UIAutopsy (health endpoint only).",
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings

    @application.get("/health", response_model=HealthResponse, tags=["health"])
    async def health() -> HealthResponse:
        active_settings: Settings = application.state.settings
        # Playwright browser automation is scheduled for Phase 4.
        return HealthResponse(
            status="ok",
            browser_ready=False,
            screenshot_ok=None,
            gemma_model=active_settings.gemma_model,
            gemma_configured=bool(active_settings.gemini_api_key),
            code_enabled=bool(active_settings.access_code),
            allow_local=active_settings.allow_local,
            busy=False,
        )

    return application


app = create_app()
