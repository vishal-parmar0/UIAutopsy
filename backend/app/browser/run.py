"""Singleton Playwright Chromium runtime with isolated contexts and SSRF route guards."""

from __future__ import annotations

import asyncio
import logging
import re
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

from app.browser.collect import (
    COLLECT_CONTROLS_JS,
    CapturedSlice,
    CollectedBatch,
    PageScanResult,
    compute_slice_offsets,
    parse_collected_controls,
)
from app.browser.state import (
    CAPTURE_STATE_JS,
    compute_state_diff,
    detect_idle_noise,
    draw_control_outline,
    redact_state_snapshot,
)
from app.config import (
    ALLOWED_SECTIONS,
    MAX_CONTROLS,
    MAX_PAGE_SLICES,
    MAX_SETUP_STEPS,
    SETTLE_MAX_MS,
)
from app.judge.rules import is_destructive_or_payment_label
from app.models import Control, SectionType, SetupStep
from app.security import ResolverFn, UrlValidationError, redact_sensitive_text, validate_url

logger = logging.getLogger("uiautopsy.browser")

VIEWPORT: dict[str, int] = {"width": 1280, "height": 720}
NAVIGATION_TIMEOUT_MS: int = 25_000
SCAN_SETTLE_MAX_MS: int = 2_500
MAX_REDIRECTS: int = 5
ALLOWED_INLINE_SCHEMES: frozenset[str] = frozenset({"data", "blob", "about"})
REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})
CONTROL_ACTION_TIMEOUT_MS: int = 5_000
IDLE_SAMPLE_DELAY_MS: int = 450
DEFAULT_SAMPLE_TEXT: str = "UIAutopsy test"
_SENSITIVE_FIELD_RE = re.compile(
    r"(?i)\b(password|passwd|passcode|otp|one[- ]time|cvv|cvc|card number|credit card|"
    r"debit card|ssn|social security|bank account|routing number|pin code|secret key|api key)\b"
)
_SAFE_TEXT_INPUT_TYPES: frozenset[str] = frozenset(
    {"text", "search", "email", "url", "tel", "number"}
)
_BLOCKED_INPUT_TYPES: frozenset[str] = frozenset({"password", "hidden", "file"})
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


@dataclass
class ControlRunEvidence:
    """Captured evidence from testing one control inside an isolated BrowserContext."""

    control_id: int
    control_name: str
    control_role: str
    locator: str
    interaction_type: str = "none"
    initial_url: str = ""
    final_url: str = ""
    box: dict[str, float] | None = None
    duration_ms: int = 0
    before_png: bytes | None = None
    after_png: bytes | None = None
    before_state: dict[str, object] = field(default_factory=dict)
    after_state: dict[str, object] = field(default_factory=dict)
    diffs: list[str] = field(default_factory=list)
    setup_diffs: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)
    console_errors: list[str] = field(default_factory=list)
    page_errors: list[str] = field(default_factory=list)
    dialogs: list[str] = field(default_factory=list)
    downloads: list[str] = field(default_factory=list)
    new_tabs: list[str] = field(default_factory=list)
    network_requests: list[str] = field(default_factory=list)
    blocked_request: bool = False
    not_found: bool = False
    unclear_reason: str = ""
    error: str = ""
    tries: int = 1
    limitations: list[str] = field(default_factory=list)

    def to_judge_dict(self) -> dict[str, object]:
        """Convert to the dictionary contract consumed by classify_deterministic_evidence()."""
        return {
            "control_id": self.control_id,
            "control_name": self.control_name,
            "control_role": self.control_role,
            "locator": self.locator,
            "diffs": list(self.diffs),
            "setup_diffs": list(self.setup_diffs),
            "console_errors": list(self.console_errors),
            "page_errors": list(self.page_errors),
            "dialogs": list(self.dialogs),
            "downloads": list(self.downloads),
            "new_tabs": list(self.new_tabs),
            "blocked_request": self.blocked_request,
            "not_found": self.not_found,
            "unclear_reason": self.unclear_reason,
            "tries": self.tries,
            "limitations": list(self.limitations),
        }


def _is_sensitive_control(control: Control) -> bool:
    input_type = (control.input_type or "").strip().lower()
    if input_type in _BLOCKED_INPUT_TYPES:
        return True
    combined = f"{control.name} {control.locator}".strip()
    return bool(_SENSITIVE_FIELD_RE.search(combined))


def _check_link_destination(base_url: str, href: str | None) -> tuple[bool, str]:
    raw = (href or "").strip()
    if not raw or raw.startswith("#"):
        return True, ""
    parsed_raw = urlsplit(raw)
    scheme_raw = parsed_raw.scheme.lower()
    if scheme_raw and scheme_raw not in {"http", "https"}:
        label = raw[:80]
        return False, f"Skipped non-web link ({scheme_raw}: {label})."
    resolved = urljoin(base_url, raw)
    parsed_resolved = urlsplit(resolved)
    if parsed_resolved.scheme.lower() not in {"http", "https"}:
        return False, f"Skipped unsupported link scheme ({parsed_resolved.scheme})."
    base_netloc = urlsplit(base_url).netloc.lower()
    dest_netloc = parsed_resolved.netloc.lower()
    if dest_netloc and base_netloc and dest_netloc != base_netloc:
        return (
            False,
            f"Skipped external link destination ({dest_netloc}) to avoid leaving target origin.",
        )
    return True, ""


def _sample_value_for_control(control: Control, sample_text: str) -> str:
    input_type = (control.input_type or "").strip().lower()
    if input_type == "email":
        return "audit@example.invalid"
    if input_type == "url":
        return "https://example.invalid"
    if input_type == "number":
        return "42"
    if input_type == "tel":
        return "5550100"
    return sample_text


def _strip_typed_form_diffs(diffs: list[str], typed_hints: list[str]) -> list[str]:
    if not typed_hints:
        return diffs
    filtered: list[str] = []
    for diff in diffs:
        if diff.startswith("Form value "):
            lowered = diff.lower()
            if any(hint in lowered for hint in typed_hints):
                continue
        filtered.append(diff)
    return filtered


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

    async def _wait_for_discovery_settle(
        self,
        page: Page,
        *,
        max_ms: int = SCAN_SETTLE_MAX_MS,
    ) -> dict[str, object]:
        """Allow delayed client-side controls to render within a strict bounded budget."""
        deadline = time.monotonic() + (max(0, max_ms) / 1000.0)
        last_snapshot: dict[str, object] = await page.evaluate(COLLECT_CONTROLS_JS)
        prev_count = len(last_snapshot.get("items", [])) if isinstance(last_snapshot, dict) else 0

        stable_rounds = 0
        while not page.is_closed():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            await asyncio.sleep(min(0.25, remaining))
            if page.is_closed():
                break
            try:
                current: dict[str, object] = await page.evaluate(COLLECT_CONTROLS_JS)
            except PlaywrightError:
                break
            cur_count = len(current.get("items", [])) if isinstance(current, dict) else 0
            last_snapshot = current
            if cur_count == prev_count and cur_count > 0:
                stable_rounds += 1
                # Wait two consecutive quiet checks (~500 ms) so short delayed injections land.
                if stable_rounds >= 2:
                    break
            else:
                stable_rounds = 0
                prev_count = cur_count

        return last_snapshot

    async def _restore_scroll(self, page: Page, scroll_x: int, scroll_y: int) -> None:
        if page.is_closed():
            return
        try:
            await page.evaluate(
                "([x, y]) => window.scrollTo({ left: x, top: y, behavior: 'instant' })",
                [scroll_x, scroll_y],
            )
        except PlaywrightError:
            pass

    async def collect_controls_from_page(
        self,
        page: Page,
        *,
        section: SectionType = "full",
        batch_offset: int = 0,
        max_controls: int = MAX_CONTROLS,
        capture_slices: bool = True,
        max_slices: int = MAX_PAGE_SLICES,
        settle_max_ms: int = SCAN_SETTLE_MAX_MS,
    ) -> tuple[CollectedBatch, list[CapturedSlice], dict[str, int]]:
        """Discover visible controls, capture up to 3 viewport slices, and restore scroll."""
        if section not in ALLOWED_SECTIONS:
            raise ValueError(f"Unsupported section {section!r}. Allowed: {ALLOWED_SECTIONS}.")
        if page.is_closed():
            raise BrowserClosedError()

        snapshot = await self._wait_for_discovery_settle(page, max_ms=settle_max_ms)
        page_height = int(snapshot.get("page_height", VIEWPORT["height"]))  # type: ignore[arg-type]
        page_width = int(snapshot.get("page_width", VIEWPORT["width"]))  # type: ignore[arg-type]
        viewport_width = int(snapshot.get("viewport_width", VIEWPORT["width"]))  # type: ignore[arg-type]
        viewport_height = int(snapshot.get("viewport_height", VIEWPORT["height"]))  # type: ignore[arg-type]
        orig_x = int(snapshot.get("scroll_x", 0))  # type: ignore[arg-type]
        orig_y = int(snapshot.get("scroll_y", 0))  # type: ignore[arg-type]
        raw_items = list(snapshot.get("items", []))  # type: ignore[arg-type]

        slices: list[CapturedSlice] = []
        try:
            if capture_slices and not page.is_closed():
                slice_plan = compute_slice_offsets(
                    page_height, viewport_height, max_slices=max_slices
                )
                for label, y_offset in slice_plan:
                    if page.is_closed():
                        break
                    await page.evaluate(
                        "([x, y]) => window.scrollTo({ left: x, top: y, behavior: 'instant' })",
                        [orig_x, y_offset],
                    )
                    # Wait one frame for scrolled viewport paint.
                    await page.evaluate(
                        "() => new Promise(resolve => requestAnimationFrame(resolve))"
                    )
                    png_bytes = await page.screenshot(type="png", full_page=False)
                    slices.append(
                        CapturedSlice(
                            label=label,
                            y_offset=y_offset,
                            image_bytes=png_bytes,
                        )
                    )
        finally:
            await self._restore_scroll(page, orig_x, orig_y)

        batch = parse_collected_controls(
            raw_items,
            section=section,
            page_height=page_height,
            viewport_height=viewport_height,
            batch_offset=batch_offset,
            max_controls=max_controls,
        )
        metrics = {
            "page_height": page_height,
            "page_width": page_width,
            "viewport_width": viewport_width,
            "viewport_height": viewport_height,
        }
        return batch, slices, metrics

    async def scan_page(
        self,
        url: str,
        *,
        section: SectionType = "full",
        batch_offset: int = 0,
        max_controls: int = MAX_CONTROLS,
        capture_slices: bool = True,
        max_slices: int = MAX_PAGE_SLICES,
        timeout_ms: int = NAVIGATION_TIMEOUT_MS,
        settle_max_ms: int = SCAN_SETTLE_MAX_MS,
    ) -> PageScanResult:
        """Open a fresh safe context, navigate, discover controls, capture slices, and close."""
        if section not in ALLOWED_SECTIONS:
            raise ValueError(f"Unsupported section {section!r}. Allowed: {ALLOWED_SECTIONS}.")

        async with self.safe_context() as (context, guard):
            page = await context.new_page()
            # Share one strict settle_max_ms budget across navigation settling and discovery.
            nav = await self.navigate_to(
                page,
                url,
                guard=guard,
                timeout_ms=timeout_ms,
                settle=False,
            )
            batch, slices, metrics = await self.collect_controls_from_page(
                page,
                section=section,
                batch_offset=batch_offset,
                max_controls=max_controls,
                capture_slices=capture_slices,
                max_slices=max_slices,
                settle_max_ms=settle_max_ms,
            )
            return PageScanResult(
                url=nav.requested_url,
                final_url=nav.final_url,
                page_title=nav.title,
                viewport_width=metrics["viewport_width"],
                viewport_height=metrics["viewport_height"],
                page_height=metrics["page_height"],
                page_width=metrics["page_width"],
                section=batch.section,
                batch_offset=batch.batch_offset,
                requested_offset=batch.requested_offset,
                total_available_controls=batch.total_available_controls,
                has_more_controls=batch.has_more_controls,
                omitted_controls=batch.omitted_controls,
                offset_reset=batch.offset_reset,
                warning=batch.warning,
                controls_note=batch.controls_note,
                controls=batch.controls,
                slices=slices,
                blocked_requests=nav.blocked_requests,
            )

    async def test_control_once(
        self,
        url: str,
        control: Control,
        *,
        controls_by_id: dict[int, Control] | None = None,
        setup_steps: list[SetupStep] | None = None,
        sample_text: str = DEFAULT_SAMPLE_TEXT,
        timeout_ms: int = NAVIGATION_TIMEOUT_MS,
        settle_max_ms: int = SCAN_SETTLE_MAX_MS,
        idle_sample_ms: int = IDLE_SAMPLE_DELAY_MS,
        action_timeout_ms: int = CONTROL_ACTION_TIMEOUT_MS,
    ) -> ControlRunEvidence:
        """Safely interact with one control in a fresh isolated SSRF-guarded BrowserContext."""
        started = time.monotonic()
        evidence = ControlRunEvidence(
            control_id=control.id,
            control_name=control.name,
            control_role=control.role,
            locator=control.locator,
            initial_url=url,
            final_url=url,
        )

        # Always validate target URL before applying pre-flight skips.
        try:
            safe_url = await self._validate_request_url(url)
        except UrlValidationError as exc:
            raise BrowserNavigationError("bad_url", str(exc)) from exc
        evidence.initial_url = safe_url
        evidence.final_url = safe_url

        # Safe interaction policies (never interact with disabled, sensitive, destructive, or external targets).
        if control.disabled:
            evidence.unclear_reason = "Control is disabled and cannot be interacted with."
            evidence.limitations.append("Disabled controls are intentionally not clicked.")
            evidence.duration_ms = int((time.monotonic() - started) * 1000)
            return evidence

        if _is_sensitive_control(control):
            evidence.unclear_reason = (
                "Skipped sensitive input field to avoid collecting credentials or personal data."
            )
            evidence.limitations.append("Password, file, OTP, and payment fields are never exercised.")
            evidence.duration_ms = int((time.monotonic() - started) * 1000)
            return evidence

        if is_destructive_or_payment_label(control.name, control.role):
            evidence.unclear_reason = (
                "Skipped potentially destructive, account-closing, or payment action for safety."
            )
            evidence.limitations.append("Irreversible and financial actions are blocked by policy.")
            evidence.duration_ms = int((time.monotonic() - started) * 1000)
            return evidence

        if control.tag == "a":
            safe_link, link_note = _check_link_destination(safe_url, control.href)
            if not safe_link:
                evidence.unclear_reason = link_note
                evidence.limitations.append("Intended destination recorded without following unsafe link.")
                evidence.duration_ms = int((time.monotonic() - started) * 1000)
                return evidence

        async with self.safe_context() as (context, guard):
            page = await context.new_page()
            pending_tasks: set[asyncio.Task[None]] = set()
            recording_events = False

            def _spawn(coro) -> None:
                task: asyncio.Task[None] = asyncio.create_task(coro)
                pending_tasks.add(task)
                task.add_done_callback(pending_tasks.discard)

            async def _handle_dialog(dialog) -> None:
                if recording_events:
                    msg = redact_sensitive_text(str(dialog.message or "")[:120])
                    evidence.dialogs.append(f"{dialog.type}: {msg}" if msg else str(dialog.type))
                try:
                    await dialog.dismiss()
                except PlaywrightError:
                    pass

            async def _handle_download(download) -> None:
                if recording_events:
                    fname = redact_sensitive_text(str(download.suggested_filename or "file")[:120])
                    evidence.downloads.append(fname)
                try:
                    await download.cancel()
                except PlaywrightError:
                    pass

            async def _handle_popup(new_page: Page) -> None:
                if new_page is page:
                    return
                if recording_events:
                    tab_url = redact_sensitive_text(str(new_page.url or "about:blank")[:160])
                    evidence.new_tabs.append(tab_url)
                try:
                    await new_page.close()
                except PlaywrightError:
                    pass

            page.on("dialog", lambda d: _spawn(_handle_dialog(d)))
            page.on("download", lambda dl: _spawn(_handle_download(dl)))
            context.on("page", lambda p: _spawn(_handle_popup(p)))

            def _on_console(msg) -> None:
                if recording_events and msg.type == "error":
                    evidence.console_errors.append(redact_sensitive_text(str(msg.text or "")[:200]))

            def _on_pageerror(err) -> None:
                if recording_events:
                    evidence.page_errors.append(redact_sensitive_text(str(err)[:200]))

            def _on_request(req) -> None:
                if recording_events and req.resource_type in {"fetch", "xhr"}:
                    path = urlsplit(req.url).path or "/"
                    evidence.network_requests.append(f"{req.method} {path[:120]}")

            page.on("console", _on_console)
            page.on("pageerror", _on_pageerror)
            page.on("request", _on_request)

            try:
                nav = await self.navigate_to(
                    page,
                    safe_url,
                    guard=guard,
                    timeout_ms=timeout_ms,
                    settle=True,
                    settle_max_ms=min(settle_max_ms, 2_500),
                )
                evidence.initial_url = nav.final_url
                evidence.final_url = nav.final_url

                # Execute optional safe setup steps before capturing idle noise & interaction evidence.
                steps_to_run = (setup_steps or [])[:MAX_SETUP_STEPS]
                if steps_to_run and controls_by_id:
                    pre_setup_state = redact_state_snapshot(await page.evaluate(CAPTURE_STATE_JS))
                    typed_hints: list[str] = []
                    for step in steps_to_run:
                        step_ctrl = controls_by_id.get(step.control_id)
                        if step_ctrl is None or step_ctrl.disabled:
                            continue
                        if _is_sensitive_control(step_ctrl) or is_destructive_or_payment_label(
                            step_ctrl.name, step_ctrl.role
                        ):
                            evidence.actions.append(f"Skipped unsafe setup step #{step.control_id}")
                            continue
                        step_loc = page.locator(step_ctrl.locator).first
                        try:
                            if await step_loc.count() == 0:
                                continue
                            if step.kind == "type":
                                val = (step.text or _sample_value_for_control(step_ctrl, sample_text))[:120]
                                await step_loc.fill(val, timeout=min(action_timeout_ms, 4_000))
                                evidence.actions.append(f"Setup type #{step.control_id} ({step_ctrl.name})")
                                if step_ctrl.name:
                                    typed_hints.append(step_ctrl.name.lower())
                                if step_ctrl.locator.startswith("#"):
                                    typed_hints.append(step_ctrl.locator[1:].lower())
                            else:
                                await step_loc.click(timeout=min(action_timeout_ms, 4_000))
                                evidence.actions.append(f"Setup click #{step.control_id} ({step_ctrl.name})")
                        except PlaywrightError:
                            evidence.actions.append(f"Setup step #{step.control_id} could not complete")
                    await self._wait_settle(page, max_ms=min(settle_max_ms, 1_500))
                    if not page.is_closed():
                        post_setup_state = redact_state_snapshot(await page.evaluate(CAPTURE_STATE_JS))
                        raw_setup_diffs = compute_state_diff(pre_setup_state, post_setup_state)
                        evidence.setup_diffs = _strip_typed_form_diffs(raw_setup_diffs, typed_hints)

                target = page.locator(control.locator).first
                if await target.count() == 0:
                    evidence.not_found = True
                    evidence.duration_ms = int((time.monotonic() - started) * 1000)
                    return evidence

                # Measure spontaneous idle mutations so clocks/spinners don't trigger false "works" verdicts.
                idle_a = redact_state_snapshot(await page.evaluate(CAPTURE_STATE_JS))
                if idle_sample_ms > 0:
                    await asyncio.sleep(idle_sample_ms / 1000.0)
                idle_b = redact_state_snapshot(await page.evaluate(CAPTURE_STATE_JS))
                noise = detect_idle_noise(idle_a, idle_b)
                evidence.before_state = idle_b

                try:
                    await target.scroll_into_view_if_needed(timeout=2_500)
                except PlaywrightError:
                    pass

                before_box: dict[str, float] | None = None
                try:
                    raw_box = await target.bounding_box(timeout=2_000)
                    if raw_box:
                        before_box = {
                            "x": round(float(raw_box["x"]), 2),
                            "y": round(float(raw_box["y"]), 2),
                            "w": round(float(raw_box["width"]), 2),
                            "h": round(float(raw_box["height"]), 2),
                        }
                except PlaywrightError:
                    before_box = {
                        "x": control.box.x,
                        "y": control.box.y,
                        "w": control.box.w,
                        "h": control.box.h,
                    }
                evidence.box = before_box

                before_raw = await page.screenshot(type="png", full_page=False)
                evidence.before_png = draw_control_outline(before_raw, before_box, control.id)

                blocked_before = guard.blocked_count
                recording_events = True

                # Dispatch safe interaction policy by control role / tag / input type.
                try:
                    if control.role in {"checkbox", "radio", "switch"}:
                        evidence.interaction_type = "toggle"
                        await target.click(timeout=action_timeout_ms)
                        evidence.actions.append(f"Toggled {control.role} '{control.name}'")
                    elif control.tag == "select":
                        evidence.interaction_type = "select"
                        options = await target.evaluate(
                            """(el) => Array.from(el.options || []).map((o) => ({
                                value: o.value,
                                disabled: Boolean(o.disabled),
                                selected: Boolean(o.selected)
                            }))"""
                        )
                        alternate = next(
                            (o["value"] for o in options if not o["disabled"] and not o["selected"]),
                            None,
                        )
                        if alternate is None:
                            evidence.unclear_reason = (
                                "Select element has no alternate enabled option to test safely."
                            )
                            evidence.limitations.append("At least two enabled options are required to test selection.")
                        else:
                            await target.select_option(value=str(alternate), timeout=action_timeout_ms)
                            evidence.actions.append(f"Selected alternate option in '{control.name}'")
                    elif (
                        control.role in {"textbox", "searchbox"}
                        or control.tag == "textarea"
                        or (
                            control.tag == "input"
                            and (control.input_type or "text").lower() in _SAFE_TEXT_INPUT_TYPES
                        )
                    ):
                        evidence.interaction_type = "type"
                        val = _sample_value_for_control(control, sample_text)
                        await target.click(timeout=min(action_timeout_ms, 3_000))
                        await target.fill(val, timeout=action_timeout_ms)
                        evidence.actions.append(f"Typed safe test value into '{control.name}'")
                    else:
                        evidence.interaction_type = "click"
                        await target.click(timeout=action_timeout_ms)
                        evidence.actions.append(f"Clicked {control.role} '{control.name}'")
                except PlaywrightTimeoutError:
                    evidence.unclear_reason = (
                        f"Timed out after {action_timeout_ms} ms while interacting with '{control.name}'."
                    )
                    evidence.limitations.append("Element may be obscured, animating, or unresponsive.")
                except PlaywrightError as exc:
                    msg = str(exc)
                    if guard.blocked_count > blocked_before or "ERR_BLOCKED_BY_CLIENT" in msg:
                        evidence.blocked_request = True
                        evidence.unclear_reason = (
                            "An outgoing request or redirect triggered by this control was blocked by SSRF security policy."
                        )
                        evidence.limitations.append("Blocked internal/private destinations are never contacted.")
                    elif page.is_closed():
                        evidence.unclear_reason = "Page closed unexpectedly during control interaction."
                    else:
                        evidence.unclear_reason = (
                            f"Could not complete interaction on '{control.name}' safely."
                        )
                        evidence.limitations.append("Browser rejected or intercepted the interaction.")

                # Allow post-interaction rendering and async event handlers to settle.
                if pending_tasks:
                    await asyncio.gather(*list(pending_tasks), return_exceptions=True)
                await self._wait_settle(page, max_ms=min(settle_max_ms, 2_500))
                if pending_tasks:
                    await asyncio.gather(*list(pending_tasks), return_exceptions=True)

                recording_events = False
                evidence.blocked_request = guard.blocked_count > blocked_before

                # Capture after state and screenshot safely (handle mid-navigation/closed pages).
                if page.is_closed():
                    evidence.final_url = guard.final_navigation_url or evidence.initial_url
                    evidence.after_state = {"url": evidence.final_url}
                else:
                    after_state: dict[str, object] | None = None
                    for attempt in range(2):
                        try:
                            after_state = redact_state_snapshot(await page.evaluate(CAPTURE_STATE_JS))
                            break
                        except PlaywrightError:
                            if attempt == 0:
                                await asyncio.sleep(0.2)
                    if after_state is None:
                        evidence.final_url = guard.final_navigation_url or page.url
                        after_state = {"url": evidence.final_url}
                    else:
                        evidence.final_url = str(after_state.get("url") or guard.final_navigation_url or page.url)
                    evidence.after_state = after_state

                    after_box: dict[str, float] | None = before_box
                    if evidence.final_url == evidence.initial_url:
                        try:
                            live_after = await target.bounding_box(timeout=1_500)
                            if live_after:
                                after_box = {
                                    "x": round(float(live_after["x"]), 2),
                                    "y": round(float(live_after["y"]), 2),
                                    "w": round(float(live_after["width"]), 2),
                                    "h": round(float(live_after["height"]), 2),
                                }
                        except PlaywrightError:
                            after_box = before_box
                    else:
                        after_box = None

                    try:
                        after_raw = await page.screenshot(type="png", full_page=False)
                        evidence.after_png = (
                            draw_control_outline(after_raw, after_box, control.id)
                            if after_box is not None
                            else after_raw
                        )
                    except PlaywrightError:
                        evidence.after_png = None

                evidence.diffs = compute_state_diff(
                    evidence.before_state,
                    evidence.after_state,
                    noise=noise,
                    events={
                        "dialogs": list(evidence.dialogs),
                        "downloads": list(evidence.downloads),
                        "new_tabs": list(evidence.new_tabs),
                    },
                )
            except asyncio.CancelledError:
                raise
            except (BrowserError, UrlValidationError):
                raise
            except PlaywrightError as exc:
                logger.warning("Unexpected Playwright error during control test (%s)", type(exc).__name__)
                evidence.error = "Browser error occurred during isolated control test."
                evidence.unclear_reason = evidence.unclear_reason or evidence.error
            finally:
                recording_events = False
                for task in list(pending_tasks):
                    task.cancel()
                if pending_tasks:
                    await asyncio.gather(*list(pending_tasks), return_exceptions=True)
                evidence.duration_ms = int((time.monotonic() - started) * 1000)

        return evidence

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
