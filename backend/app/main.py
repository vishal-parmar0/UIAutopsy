"""UIAutopsy FastAPI application factory and middleware wiring (Phase 3 foundation)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import (
    CORS_ALLOW_HEADERS,
    CORS_ALLOW_METHODS,
    TTL_SWEEP_INTERVAL_SECONDS,
    Settings,
    load_settings,
)
from app.errors import register_exception_handlers
from app.routers import health
from app.security import RateLimiter
from app.store import MemoryStore

logger = logging.getLogger("uiautopsy")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach baseline hardening response headers to every API response."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
        )
        return response


async def _ttl_sweep_loop(store: MemoryStore, interval_seconds: int) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            removed = store.cleanup_expired()
            if removed:
                logger.info("Expired %d run record(s) during TTL sweep", removed)
        except Exception as exc:  # pragma: no cover - defensive guard
            logger.error("TTL sweep error (%s)", type(exc).__name__)


def create_app(
    settings: Settings | None = None,
    *,
    store: MemoryStore | None = None,
    write_limiter: RateLimiter | None = None,
    read_limiter: RateLimiter | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings if settings is not None else load_settings()
    resolved_store = (
        store
        if store is not None
        else MemoryStore(
            base_dir=resolved_settings.tmpdir,
            ttl_seconds=resolved_settings.run_ttl_seconds,
        )
    )
    resolved_write_limiter = (
        write_limiter
        if write_limiter is not None
        else RateLimiter(
            resolved_settings.rate_limit_requests,
            resolved_settings.rate_limit_window_seconds,
        )
    )
    resolved_read_limiter = (
        read_limiter
        if read_limiter is not None
        else RateLimiter(
            resolved_settings.read_rate_limit_requests,
            resolved_settings.rate_limit_window_seconds,
        )
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = resolved_settings
        application.state.store = resolved_store
        application.state.write_limiter = resolved_write_limiter
        application.state.read_limiter = resolved_read_limiter

        sweep_task = asyncio.create_task(
            _ttl_sweep_loop(resolved_store, TTL_SWEEP_INTERVAL_SECONDS)
        )
        logger.info(
            "UIAutopsy backend started (model=%s, allow_local=%s, trust_proxy_headers=%s)",
            resolved_settings.gemma_model,
            resolved_settings.allow_local,
            resolved_settings.trust_proxy_headers,
        )
        try:
            yield
        finally:
            sweep_task.cancel()
            try:
                await sweep_task
            except asyncio.CancelledError:
                pass
            logger.info("UIAutopsy backend stopped")

    application = FastAPI(
        title="UIAutopsy API",
        version="0.3.0",
        description=(
            "Phase 3 backend foundation, security controls, and shared API contracts. "
            "Browser automation, scanning, audits, Gemma 4 analysis, fix plans, and chat "
            "are scheduled for Phases 4–10."
        ),
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings
    application.state.store = resolved_store
    application.state.write_limiter = resolved_write_limiter
    application.state.read_limiter = resolved_read_limiter

    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.frontend_origins),
        allow_credentials=False,
        allow_methods=list(CORS_ALLOW_METHODS),
        allow_headers=list(CORS_ALLOW_HEADERS),
    )
    register_exception_handlers(application)

    application.include_router(health.router)

    return application


app = create_app()
