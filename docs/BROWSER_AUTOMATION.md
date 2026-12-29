# Browser Automation Architecture — UIAutopsy

Documents the Playwright Chromium implementation in `backend/app/browser/run.py`, `collect.py`, and `state.py`. See [diagrams/browser-automation-lifecycle.md](./diagrams/browser-automation-lifecycle.md).

## Table of Contents
1. [Playwright Runtime & Lifecycle](#1-playwright-runtime--lifecycle)
2. [Browser Isolation & SSRF Interception](#2-browser-isolation--ssrf-interception)
3. [Website Navigation & Settle Strategy](#3-website-navigation--settle-strategy)
4. [Interactive Element Discovery & Pagination](#4-interactive-element-discovery--pagination)
5. [Control Testing & Setup Steps](#5-control-testing--setup-steps)
6. [State-Difference Detection & Redaction](#6-state-difference-detection--redaction)
7. [Screenshot Capture & Outline Drawing](#7-screenshot-capture--outline-drawing)
8. [Timeouts, Error Handling & Limitations](#8-timeouts-error-handling--limitations)
9. [Related Documents](#9-related-documents)

---

## 1. Playwright Runtime & Lifecycle (Implemented — Phase 4)

- **Class:** `BrowserManager` (`backend/app/browser/run.py`), integrated into FastAPI's lifespan (`backend/app/main.py`).
- **Process Strategy:** Keeps **one headless Chromium browser process** alive across the server lifetime to minimize RAM usage, guarded by an `asyncio.Lock` during idempotent `start()`/`stop()`.
- **Readiness:** `is_ready` checks live `browser.is_connected()` (never merely a startup flag). Failed startup closes partial handles and leaves `browser_ready: false`.
- **Launch Flags (`CHROMIUM_ARGS`):**
  `--no-sandbox`, `--disable-setuid-sandbox`, `--disable-dev-shm-usage`, `--disable-gpu`, `--disable-software-rasterizer`, `--disable-extensions`, `--disable-background-networking`, `--disable-background-timer-throttling`, `--disable-renderer-backgrounding`.
- **Viewport:** Fixed `1280 × 720` (`VIEWPORT`).
- **Health Probe:** `GET /health?probe=true` calls `take_health_screenshot()`, rendering local HTML (`<h1>UIAutopsy ready</h1>`) with zero external navigation and returning `503 browser_unavailable` / `503 browser_probe_failed` on failure.

## 2. Browser Isolation & SSRF Interception (Implemented — Phase 4)

Every operation creates a **fresh `BrowserContext`** via `_new_safe_context()` / `safe_context()`, closed unconditionally in `finally`:
- `service_workers="block"`
- `accept_downloads=True`
- `ignore_https_errors=False`
- `context.route("**/*", route_handler)`:
  - Allows `data`, `blob`, `about` schemes directly.
  - Validates every other request URL (including subresources) via `asyncio.to_thread(validate_url, req_url, allow_local=self.allow_local)`.
  - Uses `route.fetch(max_redirects=0)` to validate **every HTTP `3xx` redirect hop** (up to `MAX_REDIRECTS = 5`) before fulfilling — preventing Chromium from silently following redirects past `route.continue_()`. Strips cross-origin `Authorization`/`Cookie` headers on redirect.
  - Aborts prohibited requests/redirects with `"blockedbyclient"` and records blocked counts without logging raw credentials or query strings.

## 3. Website Navigation & Settle Strategy (Implemented — Phase 4)

- `BrowserManager.navigate_to()` validates the initial URL upfront via Phase 3 `validate_url()`, calls `page.goto(safe_url, wait_until="domcontentloaded", timeout=25000)`, maps timeouts/closed pages/blocked/network errors into structured `BrowserError` subclasses, and returns `NavigationResult`.
- `_wait_settle(page, max_ms=SETTLE_MAX_MS)` enforces a bounded deadline (`5000 ms` default), waits briefly for DOM readiness / short `load` slice (`<= 1500 ms`) / two animation frames + capped settle buffer, and never waits indefinitely on `networkidle` (handles long-polling/streaming safely).

> **Phase 4 Scope Note:** Sections 1–3 above are implemented and verified in `backend/app/browser/run.py`. Sections 4–7 describe the target design for Phases 5–7 and are not yet implemented in this repository.

## 4. Interactive Element Discovery & Pagination (Planned — Phase 5)

Implemented in `backend/app/browser/collect.py`:
- Evaluates `COLLECT_CONTROLS_JS` inside the page DOM to gather visible interactive elements (buttons, links, inputs, textareas, selects, ARIA interactive roles) with bounding box, accessible name, role, tag, `href`, `input_type`, `disabled`, and Playwright locator.
- **Vertical Bands & Slices:** Supports `section` in `{"full", "top", "middle", "bottom"}` and captures up to `MAX_PAGE_SLICES = 3` viewport screenshots (`Top`, `Middle`, `Bottom`).
- **Batching:** Returns at most `MAX_CONTROLS = 30` controls per batch starting at `batch_offset`.
- **Out-of-range Offset Safety:** If `batch_offset >= total_available_controls` (when `> 0`), `parse_collected_controls()` wraps `batch_offset` back to `0` (`offset_reset=True`) and `run.py` attaches a user-visible warning so empty ranges like `17–16/16` cannot occur.

## 5. Control Testing & Setup Steps

Implemented in `BrowserManager.test_control_once()`:
1. **Pre-flight Guards (before opening browser):**
   - Validates URL (`validate_url()`).
   - For `<a>` tags with non-`#` / non-`javascript:` `href`: blocks non-`http`/`https` schemes and cross-origin external hosts (`unclear_reason` returned without clicking).
   - Returns `unclear_reason="Control is disabled."` if `control.disabled`.
2. **Event Listeners:** Hooks `dialog` (auto-dismiss & log type+message), `download` (log suggested filename), `console` (`type == "error"`), `pageerror`, `request` (`fetch`/`xhr`), and `context.on("page")` (new tabs).
3. **Optional Setup Steps (`0–6`):** Runs `_run_setup_steps()` before capturing `before_snap`:
   - `scroll_into_view_if_needed(timeout=4000)`.
   - `click` (`timeout=5000`) or `type` (`fill((text)[:120], timeout=5000)`).
   - Waits `200 ms` per step, then `_wait_settle(max_ms=2000)`.
   - Saves `setup_diffs` after stripping `"Form value "` edits on the typed field so a live filter triggered by typing is forwarded to Gemma 4 without excusing a genuinely dead Search button.
4. **Idle-Noise Subtraction:** Captures DOM state twice `450 ms` apart (`idle_a`, `idle_b`) and runs `detect_idle_noise()` to ignore ticking clocks or auto-advancing carousels.
5. **Action Execution:**
   - Textboxes/searchboxes (`role in {"textbox", "searchbox"}` and `tag in {"input", "textarea"}`): `click` → `fill(sample_text)` → `press("Enter")`.
   - Other controls: `click(timeout=5000)`.
   - Intercepted pointer events (overlays) and timeouts produce descriptive `unclear_reason` messages.
6. **Post-action Check:** If `len(blocked) > blocked_before`, flags `blocked_request=True` and sets `unclear_reason`.

## 6. State-Difference Detection & Redaction

Implemented in `backend/app/browser/state.py`:
- Captures URL, title, visible text summary, interactive control states (unique keys handling duplicate labels), form values, `aria-*`/disabled attributes, theme/body styles, `localStorage` entries, dialogs, downloads, new tabs, XHR/fetch requests, console errors, and page errors.
- **Secret Redaction:** Redacts sensitive `localStorage` keys/tokens and JWT-shaped strings as `[redacted]` before computing diffs or sending summaries to Gemma 4.
- **Diff Computation:** `compute_state_diff(before_snap, after_snap, noise=noise)` returns human-readable diff lines (`[]` when nothing observable changed).

## 7. Screenshot Capture & Outline Drawing

- `before_image` and `after_image` are captured as viewport PNGs (`full_page=False`).
- `draw_control_outline()` uses Pillow to draw a highlighted bounding box and `#id` label at the live bounding box measured before/after interaction.
- Files are written to `$TMPDIR/uiautopsy/<audit_id>/` (never stored in a DB).

## 8. Timeouts, Error Handling & Limitations

| Stage | Timeout / Cap | Behavior on Failure |
|---|---|---|
| Navigation (`goto`) | `25,000 ms` | Returns `unclear_reason` ("Browser error: ...") |
| Post-load settle | `2,500 ms` | Continues silently |
| Post-click settle | `5,000 ms` (`SETTLE_MAX_MS`) | Continues with current state |
| Locate/scroll/click/fill | `4,000–5,000 ms` | Returns `unclear_reason` (overlay/timeout/not present) |
| Post-click bounding box | `1,500 ms` | Reuses `outline_box` |
| Whole control retest | `90 s` | `503 timeout` |
| Whole audit | `480 s` (`AUDIT_TIMEOUT_SECONDS`) | `state="failed"` |

**Current Limitations:**
- Fixed desktop viewport (`1280×720`) only — no mobile viewport emulation.
- Chromium only — no Firefox or WebKit cross-browser runs.
- Single batch (`<= 30` controls) per scan; does not auto-crawl multi-page flows or shadow DOM / cross-origin iframes (shadow DOM support: `UNVERIFIED` — no special piercing beyond Playwright locators).
- Target apps requiring login cannot be authenticated through a login flow vault.
- Hover-only menus, drag-and-drop, canvas-rendered games, and double-click/right-click interactions are not exercised.
- DNS rebinding TOCTOU gap exists between Python `validate_url()` and Chromium DNS lookup (see [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md)).

## 9. Related Documents

- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md)
- [AI_INTEGRATION.md](./AI_INTEGRATION.md)
- [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [diagrams/browser-automation-lifecycle.md](./diagrams/browser-automation-lifecycle.md)
