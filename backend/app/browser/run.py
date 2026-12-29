from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Awaitable, Callable
from urllib.parse import urljoin, urlparse

from playwright.async_api import Browser, BrowserContext, Page, Route, async_playwright

from app.browser.collect import COLLECT_CONTROLS_JS, parse_collected_controls
from app.browser.state import (
    CAPTURE_STATE_JS,
    StateSnapshot,
    compute_state_diff,
    detect_idle_noise,
    draw_control_outline,
    snapshot_from_js,
)
from app.config import MAX_CONTROLS, MAX_SETUP_STEPS, SETTLE_MAX_MS
from app.models import Box, Control, Step
from app.security import URLBlockedError, validate_url

CHROMIUM_ARGS = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-software-rasterizer",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
]

VIEWPORT = {"width": 1280, "height": 720}


@dataclass
class CapturedSlice:
    label: str
    y_offset: int
    image_bytes: bytes


@dataclass
class ScanPageData:
    url: str
    page_title: str
    screenshot_bytes: bytes
    viewport_width: int
    viewport_height: int
    controls: list[Control]
    omitted_controls: int
    warning: str | None = None
    controls_note: str | None = None
    slices: list[CapturedSlice] = field(default_factory=list)
    page_height: int = 720
    section: str = "full"
    batch_offset: int = 0
    total_available_controls: int = 0
    has_more_controls: bool = False


@dataclass
class ControlRunEvidence:
    control_id: int
    clicked: bool = False
    error: str | None = None
    unclear_reason: str | None = None
    blocked_request: bool = False
    diffs: list[str] = field(default_factory=list)
    setup_diffs: list[str] = field(default_factory=list)
    initial_image: bytes | None = None
    before_image: bytes | None = None
    after_image: bytes | None = None
    before_state: StateSnapshot | None = None
    after_state: StateSnapshot | None = None
    target_is_textbox: bool = False


class BrowserManager:
    """Keeps one headless Chromium instance alive to minimize memory usage."""

    def __init__(self, *, allow_local: bool = False) -> None:
        self.allow_local = allow_local
        self._playwright = None
        self._browser: Browser | None = None
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        async with self._lock:
            if self._browser and self._browser.is_connected():
                return
            if self._playwright is None:
                self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=True,
                args=CHROMIUM_ARGS,
            )

    async def stop(self) -> None:
        async with self._lock:
            if self._browser:
                await self._browser.close()
                self._browser = None
            if self._playwright:
                await self._playwright.stop()
                self._playwright = None

    def is_ready(self) -> bool:
        return bool(self._browser and self._browser.is_connected())

    async def _new_safe_context(self) -> tuple[BrowserContext, list[str]]:
        if not self.is_ready():
            await self.start()
        assert self._browser is not None
        context = await self._browser.new_context(
            viewport=VIEWPORT,
            service_workers="block",
            accept_downloads=True,
            ignore_https_errors=False,
        )
        blocked_urls: list[str] = []

        async def route_handler(route: Route) -> None:
            req_url = route.request.url
            parsed = urlparse(req_url)
            if parsed.scheme in {"data", "blob", "about"}:
                await route.continue_()
                return
            try:
                validate_url(req_url, allow_local=self.allow_local)
            except URLBlockedError:
                blocked_urls.append(req_url)
                await route.abort("blockedbyclient")
                return
            await route.continue_()

        await context.route("**/*", route_handler)
        return context, blocked_urls

    async def take_health_screenshot(self, html: str = "<h1>UIAutopsy ready</h1>") -> int:
        context, _ = await self._new_safe_context()
        try:
            page = await context.new_page()
            await page.set_content(html)
            shot = await page.screenshot(type="png")
            return len(shot)
        finally:
            await context.close()

    async def _wait_settle(self, page: Page, max_ms: int = SETTLE_MAX_MS) -> None:
        """Wait briefly for network/DOM/animations to settle without exceeding max_ms."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + (max_ms / 1000.0)
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=min(1500, max_ms))
        except Exception:
            pass
        try:
            remaining = max(250, int((deadline - loop.time()) * 1000))
            await page.wait_for_load_state("networkidle", timeout=min(1200, remaining))
        except Exception:
            pass
        # Let CSS transitions / short timers complete.
        await page.wait_for_timeout(350)

    async def scan_page(
        self,
        url: str,
        on_progress: Callable[[int, str], Awaitable[None]] | None = None,
        *,
        section: str = "full",
        batch_offset: int = 0,
    ) -> ScanPageData:
        clean_section = section if section in {"full", "top", "middle", "bottom"} else "full"
        safe_offset = max(0, int(batch_offset))
        safe_url = validate_url(url, allow_local=self.allow_local)
        context, blocked = await self._new_safe_context()
        try:
            if on_progress:
                await on_progress(25, "Opening headless Chromium and loading URL...")
            page = await context.new_page()
            resp = await page.goto(safe_url, wait_until="domcontentloaded", timeout=25000)
            if resp is None:
                raise RuntimeError("No response received from the target URL.")
            content_type = (resp.headers.get("content-type") or "").lower()
            if content_type and "html" not in content_type and "xml" not in content_type:
                raise ValueError(f"Target URL did not return an HTML page (got '{content_type}').")
            if resp.status >= 400:
                raise RuntimeError(f"Target URL returned HTTP status {resp.status}.")
            if blocked and urlparse(page.url).netloc != urlparse(safe_url).netloc:
                raise URLBlockedError("Redirect to a blocked address was stopped.")

            if on_progress:
                await on_progress(42, "Waiting for scripts and collecting clickable controls...")
            await self._wait_settle(page, max_ms=3500)

            # Wait briefly for late client-side hydration / JS redirects before giving up with 0 controls.
            loop = asyncio.get_running_loop()
            hydrate_deadline = loop.time() + (9.0 if resp.status == 202 else 5.0)
            raw = None
            eval_opts = {
                "maxControls": MAX_CONTROLS,
                "offset": safe_offset,
                "section": clean_section,
            }
            while True:
                try:
                    raw = await page.evaluate(COLLECT_CONTROLS_JS, eval_opts)
                except Exception as exc:
                    # Page may be mid-navigation during an automatic redirect; retry until deadline.
                    if "Execution context was destroyed" in str(exc) and loop.time() < hydrate_deadline:
                        await page.wait_for_timeout(400)
                        continue
                    raise
                if raw and (raw.get("controls") or raw.get("total_available_controls", 0) > 0):
                    break
                if loop.time() >= hydrate_deadline:
                    break
                await page.wait_for_timeout(500)
                await self._wait_settle(page, max_ms=1500)

            assert raw is not None
            controls, omitted, title, has_password = parse_collected_controls(raw)
            vh = int(raw.get("viewport_height", VIEWPORT["height"]))
            vw = int(raw.get("viewport_width", VIEWPORT["width"]))
            page_height = max(vh, int(raw.get("page_height", vh)))
            total_available = int(raw.get("total_available_controls", len(controls) + omitted))
            actual_offset = int(raw.get("batch_offset", safe_offset))
            has_more = bool(raw.get("has_more_controls", omitted > 0))

            if on_progress:
                await on_progress(58, f"Found {len(controls)} controls — capturing scrolled page slices...")

            # Capture crisp viewport-height slices instead of squashing a tall full page into one frame.
            max_scroll = max(0, page_height - vh)
            if clean_section == "top":
                slice_plan = [("Top", 0)]
            elif clean_section == "middle":
                mid_y = max(0, min(max_scroll, max_scroll // 2))
                slice_plan = [("Middle", mid_y)]
            elif clean_section == "bottom":
                slice_plan = [("Bottom", max_scroll)]
            else:
                if max_scroll <= 120:
                    slice_plan = [("Top", 0)]
                elif max_scroll <= 1200:
                    slice_plan = [("Top", 0), ("Bottom", max_scroll)]
                else:
                    slice_plan = [
                        ("Top", 0),
                        ("Middle", max_scroll // 2),
                        ("Bottom", max_scroll),
                    ]

            slices: list[CapturedSlice] = []
            for label, target_y in slice_plan:
                try:
                    await page.evaluate("y => window.scrollTo(0, y)", target_y)
                    await page.wait_for_timeout(180)
                    actual_y = int(await page.evaluate("() => Math.round(window.scrollY)"))
                    shot = await page.screenshot(type="png", full_page=False)
                    slices.append(CapturedSlice(label=label, y_offset=actual_y, image_bytes=shot))
                except Exception:
                    if not slices:
                        shot = await page.screenshot(type="png", full_page=False)
                        slices.append(CapturedSlice(label=label, y_offset=0, image_bytes=shot))
            try:
                await page.evaluate("() => window.scrollTo(0, 0)")
            except Exception:
                pass

            primary_shot = slices[0].image_bytes

            warning = None
            if raw.get("offset_reset") and total_available > 0:
                warning = (
                    f"Requested control batch starting at #{safe_offset + 1}, but only {total_available} "
                    f"controls exist in this section. Showing controls 1–{len(controls)} instead."
                )
            elif has_password and len(controls) <= 6:
                warning = "This page appears to require a login. Password-protected pages are not supported."

            note = None
            if has_more or omitted > 0:
                end_num = actual_offset + len(controls)
                note = f"Showing controls {actual_offset + 1}–{end_num} of {total_available} in '{clean_section}' section."
            elif len(controls) == 0:
                note = f"No visible clickable controls were found in '{clean_section}' section."

            return ScanPageData(
                url=page.url,
                page_title=title,
                screenshot_bytes=primary_shot,
                viewport_width=vw,
                viewport_height=vh,
                controls=controls,
                omitted_controls=omitted,
                warning=warning,
                controls_note=note,
                slices=slices,
                page_height=page_height,
                section=clean_section,
                batch_offset=actual_offset,
                total_available_controls=total_available,
                has_more_controls=has_more,
            )
        finally:
            await context.close()

    async def _run_setup_steps(
        self,
        page: Page,
        steps: list[Step],
        controls_by_id: dict[int, Control],
    ) -> str | None:
        if len(steps) > MAX_SETUP_STEPS:
            return f"Too many setup steps (max {MAX_SETUP_STEPS})."
        for idx, step in enumerate(steps, start=1):
            ctrl = controls_by_id.get(step.control_id)
            if ctrl is None:
                return f"Setup step {idx} referenced unknown control id {step.control_id}."
            loc = page.locator(ctrl.locator).first
            try:
                await loc.scroll_into_view_if_needed(timeout=4000)
                if step.kind == "click":
                    await loc.click(timeout=5000)
                elif step.kind == "type":
                    await loc.fill((step.text or "")[:120], timeout=5000)
                else:
                    return f"Setup step {idx} used unsupported action '{step.kind}'."
                await page.wait_for_timeout(200)
            except Exception as exc:
                return f"Setup step {idx} ({step.kind} on '{ctrl.name}') failed: {str(exc)[:140]}"
        await self._wait_settle(page, max_ms=2000)
        return None

    async def test_control_once(
        self,
        url: str,
        control: Control,
        setup_steps: list[Step],
        controls_by_id: dict[int, Control],
        *,
        sample_text: str = "UIAutopsy sample",
    ) -> ControlRunEvidence:
        safe_url = validate_url(url, allow_local=self.allow_local)
        evidence = ControlRunEvidence(
            control_id=control.id,
            target_is_textbox=control.role in {"textbox", "searchbox"} and control.tag in {"input", "textarea"},
        )

        # Check external links before opening/clicking.
        if control.tag == "a" and control.href:
            href = control.href.strip()
            if href and not href.startswith("#") and not href.startswith("javascript:"):
                resolved = urljoin(safe_url, href)
                base_host = (urlparse(safe_url).hostname or "").lower()
                dest_host = (urlparse(resolved).hostname or "").lower()
                dest_scheme = urlparse(resolved).scheme.lower()
                if dest_scheme not in {"http", "https"}:
                    evidence.unclear_reason = f"Link uses non-web scheme '{dest_scheme}' and was not followed."
                    return evidence
                if dest_host and dest_host != base_host:
                    evidence.unclear_reason = f"Link points to external site '{dest_host}'; not followed."
                    return evidence

        if control.disabled:
            evidence.unclear_reason = "Control is disabled."
            return evidence

        context, blocked = await self._new_safe_context()
        dialogs: list[str] = []
        downloads: list[str] = []
        new_tabs: list[str] = []
        network_requests: list[str] = []
        console_errors: list[str] = []
        page_errors: list[str] = []

        try:
            page = await context.new_page()

            async def on_dialog(dialog) -> None:
                dialogs.append(f"{dialog.type}: {dialog.message}")
                try:
                    await dialog.dismiss()
                except Exception:
                    pass

            page.on("dialog", lambda d: asyncio.create_task(on_dialog(d)))
            page.on("download", lambda dl: downloads.append(dl.suggested_filename or "download"))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("request", lambda req: network_requests.append(f"{req.method} {req.url}") if req.resource_type in {"fetch", "xhr"} else None)
            context.on("page", lambda new_page: new_tabs.append(new_page.url or "about:blank") if new_page is not page else None)

            await page.goto(safe_url, wait_until="domcontentloaded", timeout=25000)
            await self._wait_settle(page, max_ms=2500)

            initial_snap: StateSnapshot | None = None
            initial_png: bytes | None = None
            if setup_steps:
                initial_snap = snapshot_from_js(await page.evaluate(CAPTURE_STATE_JS))
                try:
                    initial_png = await page.screenshot(type="png", full_page=False)
                except Exception:
                    initial_png = None
                setup_err = await self._run_setup_steps(page, setup_steps, controls_by_id)
                if setup_err:
                    evidence.unclear_reason = setup_err
                    if blocked:
                        evidence.blocked_request = True
                    return evidence

            loc = page.locator(control.locator).first
            try:
                if await loc.count() == 0:
                    try:
                        await loc.wait_for(state="attached", timeout=5000)
                    except Exception:
                        pass
                count = await loc.count()
                if count == 0:
                    evidence.unclear_reason = "Control was no longer present after setup."
                    return evidence
                await loc.scroll_into_view_if_needed(timeout=4000)
                await page.wait_for_timeout(150)
                raw_box = await loc.bounding_box(timeout=4000)
            except Exception as exc:
                evidence.unclear_reason = f"Could not locate or scroll to control: {str(exc)[:140]}"
                return evidence

            outline_box = (
                Box(x=raw_box["x"], y=raw_box["y"], w=raw_box["width"], h=raw_box["height"])
                if raw_box
                else control.box
            )

            # Detect idle changes (clocks/carousels) before acting.
            idle_a = snapshot_from_js(await page.evaluate(CAPTURE_STATE_JS))
            await page.wait_for_timeout(450)
            idle_b = snapshot_from_js(await page.evaluate(CAPTURE_STATE_JS))
            noise = detect_idle_noise(idle_a, idle_b)

            before_snap = idle_b
            before_snap.dialogs = list(dialogs)
            before_snap.downloads = list(downloads)
            before_snap.new_tabs = list(new_tabs)
            before_snap.network_requests = list(network_requests)
            before_snap.console_errors = list(console_errors)
            before_snap.page_errors = list(page_errors)
            before_png = await page.screenshot(type="png", full_page=False)
            evidence.before_image = draw_control_outline(before_png, outline_box, label=f"#{control.id}")
            evidence.before_state = before_snap

            if initial_snap is not None:
                raw_setup_diffs = compute_state_diff(initial_snap, before_snap, noise=noise)
                # Ignore plain form-value edits on the typed field so dead search buttons still fail.
                evidence.setup_diffs = [
                    d for d in raw_setup_diffs if not d.startswith("Form value ")
                ]
                if initial_png is not None:
                    evidence.initial_image = draw_control_outline(initial_png, outline_box, label=f"#{control.id}")

            blocked_before = len(blocked)

            try:
                if evidence.target_is_textbox:
                    await loc.click(timeout=5000)
                    await loc.fill(sample_text, timeout=5000)
                    await loc.press("Enter", timeout=2000)
                else:
                    await loc.click(timeout=5000)
                evidence.clicked = True
            except Exception as exc:
                msg = str(exc)
                if "intercepts pointer events" in msg:
                    evidence.unclear_reason = "Control is covered by another element or overlay."
                elif "Timeout" in msg:
                    evidence.unclear_reason = "Action timed out waiting for the control."
                else:
                    evidence.unclear_reason = f"Click failed: {msg[:140]}"
                return evidence

            await self._wait_settle(page, max_ms=SETTLE_MAX_MS)

            if len(blocked) > blocked_before:
                evidence.blocked_request = True
                evidence.unclear_reason = "A request triggered by this control was blocked by security rules."
                return evidence

            after_snap = snapshot_from_js(await page.evaluate(CAPTURE_STATE_JS))
            after_snap.dialogs = list(dialogs)
            after_snap.downloads = list(downloads)
            after_snap.new_tabs = list(new_tabs)
            after_snap.network_requests = list(network_requests)
            after_snap.console_errors = list(console_errors)
            after_snap.page_errors = list(page_errors)

            try:
                after_raw_box = await loc.bounding_box(timeout=1500)
                after_box = (
                    Box(
                        x=after_raw_box["x"],
                        y=after_raw_box["y"],
                        w=after_raw_box["width"],
                        h=after_raw_box["height"],
                    )
                    if after_raw_box
                    else outline_box
                )
            except Exception:
                after_box = outline_box

            after_png = await page.screenshot(type="png", full_page=False)
            evidence.after_image = draw_control_outline(after_png, after_box, label=f"#{control.id}")
            evidence.after_state = after_snap
            evidence.diffs = compute_state_diff(before_snap, after_snap, noise=noise)
            return evidence
        except URLBlockedError as exc:
            evidence.blocked_request = True
            evidence.unclear_reason = str(exc)
            return evidence
        except Exception as exc:
            evidence.error = str(exc)[:200]
            evidence.unclear_reason = f"Browser error: {str(exc)[:140]}"
            return evidence
        finally:
            await context.close()
