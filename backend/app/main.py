"""UIAutopsy FastAPI application factory and middleware wiring (Phase 4 runtime)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.browser.run import BrowserError, BrowserManager
from app.config import (
    CORS_ALLOW_HEADERS,
    CORS_ALLOW_METHODS,
    TTL_SWEEP_INTERVAL_SECONDS,
    Settings,
    load_settings,
)
from app.errors import register_exception_handlers
from app.gemma import default_gemma_factory
from app.routers import assist, audits, health, scans
from app.security import RateLimiter
from app.store import MemoryStore

logger = logging.getLogger("uiautopsy")
_UNSET: Any = object()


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
        if not request.url.path.startswith("/audits/") or "/images/" not in request.url.path:
            response.headers.setdefault("Cache-Control", "no-store")
        # Emit HSTS only when the connection is confirmed HTTPS (never over plain HTTP dev).
        settings: Settings | None = getattr(request.app.state, "settings", None)
        is_https = request.url.scheme.lower() == "https"
        if not is_https and settings is not None and settings.trust_proxy_headers:
            fwd = request.headers.get("x-forwarded-proto", "")
            if fwd and fwd.split(",")[-1].strip().lower() == "https":
                is_https = True
        if is_https:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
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
    browser: BrowserManager | None = None,
    write_limiter: RateLimiter | None = None,
    read_limiter: RateLimiter | None = None,
    gemma_factory: Any = _UNSET,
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
    resolved_browser = (
        browser
        if browser is not None
        else BrowserManager(allow_local=resolved_settings.allow_local)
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

    resolved_gemma_factory = (
        default_gemma_factory if gemma_factory is _UNSET else gemma_factory
    )
    scan_tasks: dict[str, asyncio.Task[None]] = {}
    audit_tasks: dict[str, asyncio.Task[None]] = {}
    cancelled_audits: set[str] = set()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = resolved_settings
        application.state.store = resolved_store
        application.state.browser = resolved_browser
        application.state.write_limiter = resolved_write_limiter
        application.state.read_limiter = resolved_read_limiter
        application.state.gemma_factory = resolved_gemma_factory
        application.state.scan_tasks = scan_tasks
        application.state.audit_tasks = audit_tasks
        application.state.cancelled_audits = cancelled_audits

        try:
            await resolved_browser.start()
        except BrowserError as exc:
            # Keep server alive so /health honestly reports browser_ready=false.
            logger.error("Chromium startup incomplete (%s)", exc.code)

        sweep_task = asyncio.create_task(
            _ttl_sweep_loop(resolved_store, TTL_SWEEP_INTERVAL_SECONDS)
        )
        logger.info(
            "UIAutopsy backend started (model=%s, allow_local=%s, trust_proxy_headers=%s, browser_ready=%s)",
            resolved_settings.gemma_model,
            resolved_settings.allow_local,
            resolved_settings.trust_proxy_headers,
            resolved_browser.is_ready,
        )
        try:
            yield
        finally:
            for active_task in [*scan_tasks.values(), *audit_tasks.values()]:
                if not active_task.done():
                    active_task.cancel()
            pending = [*scan_tasks.values(), *audit_tasks.values()]
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            sweep_task.cancel()
            try:
                await sweep_task
            except asyncio.CancelledError:
                pass
            await resolved_browser.stop()
            logger.info("UIAutopsy backend stopped")

    application = FastAPI(
        title="UIAutopsy API",
        version="0.6.0",
        description=(
            "UIAutopsy backend API with SSRF-hardened Playwright Chromium control testing, "
            "deterministic state analysis, and Gemma 4 AI integration."
        ),
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings
    application.state.store = resolved_store
    application.state.browser = resolved_browser
    application.state.write_limiter = resolved_write_limiter
    application.state.read_limiter = resolved_read_limiter
    application.state.gemma_factory = resolved_gemma_factory
    application.state.scan_tasks = scan_tasks
    application.state.audit_tasks = audit_tasks
    application.state.cancelled_audits = cancelled_audits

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
    application.include_router(scans.router)
    application.include_router(audits.router)
    application.include_router(assist.router)

    return application


app = create_app()
