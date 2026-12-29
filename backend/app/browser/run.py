"""Singleton Playwright Chromium runtime with isolated contexts and SSRF route guards."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

from playwright.async_api import (
    Browser,
    BrowserContext,
    Error as PlaywrightError,
    Page,
    Playwright,
    Route,
    TimeoutError as PlaywrightTimeoutError,
    async_playwright,
)

from app.config import SETTLE_MAX_MS
from app.security import ResolverFn, UrlValidationError, validate_url

logger = logging.getLogger("uiautopsy.browser")

VIEWPORT: dict[str, int] = {"width": 1280, "height": 720}
NAVIGATION_TIMEOUT_MS: int = 25_000
MAX_REDIRECTS: int = 5
ALLOWED_INLINE_SCHEMES: frozenset[str] = frozenset({"data", "blob", "about"})
REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})
HEALTH_PROBE_HTML: str = "<!doctype html><html><head><title>UIAutopsy</title></head><body><h1>UIAutopsy ready</h1></body></html>"

CHROMIUM_ARGS: tuple[str, ...] = (
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-software-rasterizer",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
)


class BrowserError(RuntimeError):
    """Base structured browser automation error safe to map into API envelopes."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class BrowserUnavailableError(BrowserError):
    """Raised when headless Chromium is not initialized or cannot start."""

    def __init__(self, message: str = "Browser runtime is not available.") -> None:
        super().__init__("browser_unavailable", message)


class BrowserNavigationError(BrowserError):
    """Raised when a navigation is blocked, unreachable, or returns a fatal error."""


class BrowserTimeoutError(BrowserError):
    """Raised when a navigation or browser operation exceeds its timeout."""

    def __init__(self, message: str = "Navigation timed out.") -> None:
        super().__init__("timeout", message)


class BrowserClosedError(BrowserError):
    """Raised when a browser page or context closes unexpectedly."""

    def __init__(self, message: str = "Browser page closed unexpectedly.") -> None:
        super().__init__("unreachable", message)


@dataclass
class _ContextGuardState:
    blocked_count: int = 0
    final_navigation_url: str | None = None
    blocked_reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class NavigationResult:
    """Structured result of safe navigation (no raw internal exceptions or secrets)."""

    requested_url: str
    final_url: str
    status: int | None
    title: str
    blocked_requests: int


class BrowserManager:
    """Manages one shared headless Chromium process across isolated BrowserContexts."""

    def __init__(
        self,
        *,
        allow_local: bool = False,
        resolver: ResolverFn | None = None,
        chromium_args: tuple[str, ...] = CHROMIUM_ARGS,
    ) -> None:
        self.allow_local = allow_local
        self._resolver = resolver
        self._chromium_args = chromium_args
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._lifecycle_lock = asyncio.Lock()

    @property
    def is_ready(self) -> bool:
        """Return True only when Chromium is launched and actively connected."""
        if self._browser is None:
            return False
        try:
            return self._browser.is_connected()
        except Exception:
            return False

    @property
    def active_context_count(self) -> int:
        """Expose current open context count for observability and cleanup tests."""
        if self._browser is None:
            return 0
        try:
            return len(self._browser.contexts)
        except Exception:
            return 0

    async def start(self) -> None:
        """Start Playwright and launch one shared Chromium instance (idempotent)."""
        async with self._lifecycle_lock:
            if self.is_ready:
                return
            # Clean any stale partial handles before re-initializing.
            await self._close_handles_unlocked()

            pw: Playwright | None = None
            browser: Browser | None = None
            try:
                pw = await async_playwright().start()
                browser = await pw.chromium.launch(
                    headless=True,
                    args=list(self._chromium_args),
                )
                self._playwright = pw
                self._browser = browser
                logger.info("Playwright Chromium started (headless, single shared process)")
            except Exception as exc:
                logger.error("Failed to start Playwright Chromium (%s)", type(exc).__name__)
                if browser is not None:
                    try:
                        await browser.close()
                    except Exception:
                        pass
                if pw is not None:
                    try:
                        await pw.stop()
                    except Exception:
                        pass
                self._browser = None
                self._playwright = None
                raise BrowserUnavailableError(
                    "Could not start headless Chromium runtime."
                ) from exc

    async def stop(self) -> None:
        """Close Chromium and stop Playwright cleanly (idempotent)."""
        async with self._lifecycle_lock:
            await self._close_handles_unlocked()
            logger.info("Playwright Chromium stopped")

    async def _close_handles_unlocked(self) -> None:
        browser = self._browser
        pw = self._playwright
        self._browser = None
        self._playwright = None

        if browser is not None:
            for ctx in list(browser.contexts):
                try:
                    await ctx.close()
                except Exception:
                    pass
            try:
                await browser.close()
            except Exception:
                pass

        if pw is not None:
            try:
                await pw.stop()
            except Exception:
                pass

    async def _safe_abort(self, route: Route, error_code: str = "blockedbyclient") -> None:
        try:
            await route.abort(error_code)
        except PlaywrightError:
            pass

    async def _validate_request_url(self, raw_url: str) -> str:
        return await asyncio.to_thread(
            validate_url,
            raw_url,
            allow_local=self.allow_local,
            resolver=self._resolver,
        )

    def _build_route_handler(self, guard: _ContextGuardState):
        async def route_handler(route: Route) -> None:
            request = route.request
            req_url = request.url or ""
            scheme = urlsplit(req_url).scheme.lower()

            if scheme in ALLOWED_INLINE_SCHEMES:
                try:
                    await route.continue_()
                except PlaywrightError:
                    pass
                return

            try:
                current_url = await self._validate_request_url(req_url)
            except UrlValidationError as exc:
                guard.blocked_count += 1
                guard.blocked_reasons.append("ssrf_blocked")
                logger.warning("Blocked disallowed browser request (%s)", exc.__class__.__name__)
                await self._safe_abort(route, "blockedbyclient")
                return

            # Validate every HTTP redirect hop explicitly because Playwright route.continue_()
            # lets Chromium follow 3xx redirects internally without re-invoking route handlers.
            method = request.method
            headers = dict(request.headers)
            post_data = request.post_data_buffer
            is_navigation = request.is_navigation_request()

            for hop in range(MAX_REDIRECTS + 1):
                try:
                    fetch_kwargs: dict[str, object] = {
                        "url": current_url,
                        "method": method,
                        "headers": headers,
                        "max_redirects": 0,
                    }
                    if post_data is not None and method.upper() not in {"GET", "HEAD"}:
                        fetch_kwargs["data"] = post_data
                    response = await route.fetch(**fetch_kwargs)
                except PlaywrightError:
                    await self._safe_abort(route, "connectionfailed")
                    return

                location = response.headers.get("location")
                if response.status in REDIRECT_STATUSES and location:
                    next_raw = urljoin(current_url, location)
                    try:
                        await response.dispose()
                    except PlaywrightError:
                        pass

                    if hop >= MAX_REDIRECTS:
                        guard.blocked_count += 1
                        guard.blocked_reasons.append("too_many_redirects")
                        logger.warning("Blocked browser redirect loop exceeding %d hops", MAX_REDIRECTS)
                        await self._safe_abort(route, "blockedbyclient")
                        return

                    try:
                        next_url = await self._validate_request_url(next_raw)
                    except UrlValidationError:
                        guard.blocked_count += 1
                        guard.blocked_reasons.append("redirect_blocked")
                        logger.warning("Blocked disallowed browser redirect target")
                        await self._safe_abort(route, "blockedbyclient")
                        return

                    # Avoid leaking credentials across cross-origin redirects.
                    if (
                        urlsplit(current_url).netloc.lower()
                        != urlsplit(next_url).netloc.lower()
                    ):
                        headers = {
                            k: v
                            for k, v in headers.items()
                            if k.lower() not in {"authorization", "cookie"}
                        }
                    if response.status in {301, 302, 303} and method.upper() not in {"GET", "HEAD"}:
                        method = "GET"
                        post_data = None
                    # Drop stale Host header so fetch targets the redirected host cleanly.
                    headers = {k: v for k, v in headers.items() if k.lower() != "host"}
                    current_url = next_url
                    continue

                if is_navigation:
                    guard.final_navigation_url = current_url
                try:
                    await route.fulfill(response=response)
                except PlaywrightError:
                    pass
                return

        return route_handler

    async def _new_safe_context(self) -> tuple[BrowserContext, _ContextGuardState]:
        """Create an isolated BrowserContext with SSRF route interception registered."""
        if not self.is_ready or self._browser is None:
            raise BrowserUnavailableError("Browser runtime is not ready.")

        context: BrowserContext | None = None
        guard = _ContextGuardState()
        try:
            context = await self._browser.new_context(
                viewport=dict(VIEWPORT),
                service_workers="block",
                accept_downloads=True,
                ignore_https_errors=False,
            )
            await context.route("**/*", self._build_route_handler(guard))
            return context, guard
        except Exception as exc:
            if context is not None:
                try:
                    await context.close()
                except Exception:
                    pass
            logger.error("Failed to create safe browser context (%s)", type(exc).__name__)
            raise BrowserError(
                "browser_error",
                "Could not initialize an isolated browser context.",
            ) from exc

    @asynccontextmanager
    async def safe_context(self) -> AsyncIterator[tuple[BrowserContext, _ContextGuardState]]:
        """Yield an isolated, SSRF-guarded BrowserContext and always close it in finally."""
        context, guard = await self._new_safe_context()
        try:
            yield context, guard
        finally:
            try:
                await context.close()
            except Exception:
                pass

    async def _wait_settle(self, page: Page, *, max_ms: int = SETTLE_MAX_MS) -> None:
        """Wait briefly for initial client-side rendering without hanging on networkidle."""
        if max_ms <= 0 or page.is_closed():
            return

        deadline = time.monotonic() + (max_ms / 1000.0)

        def remaining_ms() -> int:
            return max(0, int((deadline - time.monotonic()) * 1000))

        try:
            rem = remaining_ms()
            if rem <= 0 or page.is_closed():
                return
            await page.wait_for_load_state("domcontentloaded", timeout=rem)

            # Give load a short bounded slice; ignore timeouts from slow/streaming resources.
            rem = remaining_ms()
            if rem > 0 and not page.is_closed():
                load_slice = min(rem, 1500)
                try:
                    await page.wait_for_load_state("load", timeout=load_slice)
                except PlaywrightTimeoutError:
                    pass

            # Wait up to two animation frames for ordinary client-side painting.
            rem = remaining_ms()
            if rem > 0 and not page.is_closed():
                try:
                    await asyncio.wait_for(
                        page.evaluate(
                            "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
                        ),
                        timeout=max(0.05, rem / 1000.0),
                    )
                except (asyncio.TimeoutError, PlaywrightTimeoutError):
                    pass

            # Small bounded settle buffer capped by remaining budget.
            rem = remaining_ms()
            if rem > 0 and not page.is_closed():
                await asyncio.sleep(min(0.25, rem / 1000.0))
        except (PlaywrightTimeoutError, asyncio.TimeoutError):
            return
        except PlaywrightError:
            return

    async def navigate_to(
        self,
        page: Page,
        url: str,
        *,
        guard: _ContextGuardState | None = None,
        timeout_ms: int = NAVIGATION_TIMEOUT_MS,
        settle: bool = True,
        settle_max_ms: int = SETTLE_MAX_MS,
    ) -> NavigationResult:
        """Validate URL and navigate safely with domcontentloaded and bounded settle."""
        try:
            safe_url = await self._validate_request_url(url)
        except UrlValidationError as exc:
            raise BrowserNavigationError("bad_url", str(exc)) from exc

        if page.is_closed():
            raise BrowserClosedError()

        if guard is not None:
            guard.final_navigation_url = None

        try:
            response = await page.goto(
                safe_url,
                wait_until="domcontentloaded",
                timeout=timeout_ms,
            )
        except PlaywrightTimeoutError as exc:
            raise BrowserTimeoutError(
                f"Navigation timed out after {timeout_ms} ms."
            ) from exc
        except PlaywrightError as exc:
            message = str(exc)
            if "ERR_BLOCKED_BY_CLIENT" in message:
                raise BrowserNavigationError(
                    "bad_url",
                    "Navigation was blocked by security policy.",
                ) from exc
            if "Target page, context or browser has been closed" in message or page.is_closed():
                raise BrowserClosedError() from exc
            logger.warning("Browser navigation failed (%s)", type(exc).__name__)
            raise BrowserNavigationError(
                "unreachable",
                "Could not load the target URL.",
            ) from exc

        if settle:
            await self._wait_settle(page, max_ms=settle_max_ms)

        if page.is_closed():
            raise BrowserClosedError()

        try:
            title = await page.title()
        except PlaywrightError:
            title = ""

        final_url = (
            guard.final_navigation_url
            if guard is not None and guard.final_navigation_url
            else page.url
        )
        return NavigationResult(
            requested_url=safe_url,
            final_url=final_url,
            status=response.status if response is not None else None,
            title=title,
            blocked_requests=guard.blocked_count if guard is not None else 0,
        )

    async def take_health_screenshot(self) -> bytes:
        """Verify Chromium can create an isolated context and capture a PNG screenshot."""
        if not self.is_ready:
            raise BrowserUnavailableError("Browser runtime is not ready.")

        async with self.safe_context() as (context, _guard):
            page = await context.new_page()
            try:
                await page.set_content(HEALTH_PROBE_HTML, wait_until="domcontentloaded")
                png_bytes = await page.screenshot(type="png", full_page=False)
                if not png_bytes:
                    raise BrowserError(
                        "browser_probe_failed",
                        "Browser screenshot probe returned empty image data.",
                    )
                return png_bytes
            except BrowserError:
                raise
            except Exception as exc:
                logger.error("Health screenshot probe failed (%s)", type(exc).__name__)
                raise BrowserError(
                    "browser_probe_failed",
                    "Browser screenshot probe failed.",
                ) from exc
