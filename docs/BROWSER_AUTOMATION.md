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

> **Phase 6 Status Note:** Sections 1–7 are implemented and verified (`backend/app/browser/run.py`, `collect.py`, `state.py`, `backend/app/judge/rules.py`, `verdict.py`, and `services/{scan_service,audit_service}.py`).

## 4. Interactive Element Discovery & Pagination (Implemented — Phase 5)

Implemented in `backend/app/browser/collect.py` and exposed internally via `BrowserManager.scan_page()` and `collect_controls_from_page()` (no new HTTP scan endpoint mounted in Phase 5):
- **Supported elements (`COLLECT_CONTROLS_JS`):** `button`, `a[href]`, `input` (excluding `type="hidden"`), `textarea`, `select`, and ARIA roles `button`, `link`, `checkbox`, `radio`, `switch`, `tab`, `menuitem`, `combobox`, `option`. Deduplicates matched DOM nodes via `Set`.
- **Fields collected (`models.Control`):** `id` (1-indexed within batch), `tag`, `role`, `name` (whitespace-normalized, `<= 120` chars), `href`, `input_type`, `disabled` (preserved rather than excluded), document-absolute `box` (`x`, `y`, `w`, `h`), and deterministic CSS `locator`.
- **Accessible name precedence:** `aria-label` → `aria-labelledby` → associated `<label>` (`el.labels`) → input `value` (`button`/`submit`/`reset`), `alt` (`image`), `placeholder`, `title`, `name` → element `innerText`/`textContent` → child `img[alt]` → `title`.
- **Visibility rules:** Excludes `hidden`, `aria-hidden="true"`, ancestor/self `display: none`, `visibility: hidden`/`collapse`, zero client rects, and bounding boxes `< 4×4 px`. Off-screen elements remain eligible using document-absolute coordinates.
- **Delayed client-side controls:** Single bounded `SCAN_SETTLE_MAX_MS = 2500` budget polling `COLLECT_CONTROLS_JS` until two consecutive quiet checks (`~250 ms` apart) — never waits on `networkidle`.
- **Vertical sections:** `full` returns all eligible controls; `top`, `middle`, and `bottom` assign each element to exactly one disjoint vertical third using its vertical center `y + h/2` (no cross-section duplicates).
- **Viewport slices:** `compute_slice_offsets()` captures at most `MAX_PAGE_SLICES = 3` viewport-only (`full_page=False`) PNG slices (`Top`, `Middle`, `Bottom`), restoring the original `(scrollX, scrollY)` in a `finally` block even on exception.
- **Batch pagination & offset reset:** `MAX_CONTROLS = 30` per batch. When `batch_offset >= total_available_controls` (and `total_available_controls > 0`), resets `batch_offset` to `0`, sets `offset_reset=True`, and includes a clear `warning` (never produces empty ranges like `17–16/16`). Empty pages return `[]` with `offset_reset=False`.
- **Known limitations:** Shadow DOM piercing and cross-origin `<iframe>` traversal are not implemented; `opacity: 0` elements with valid boxes are retained (to avoid hiding custom-styled inputs); `scan_page()` is exposed via `POST /scan` and `POST /scans` (Phase 6).

## 5. Control Testing & Setup Steps (Implemented — Phase 6)

Implemented in `BrowserManager.test_control_once()` (`backend/app/browser/run.py`):
1. **Pre-flight Guards (before opening browser):**
   - Validates target URL via `validate_url()`.
   - Skips disabled controls (`unclear_reason`).
   - Skips sensitive inputs (`password`, `file`, `hidden`, OTP, CVV, card/bank/SSN patterns).
   - Skips clearly irreversible/financial labels via `is_destructive_or_payment_label()`. Generic item-row deletion (e.g., `"Delete Review design mockup"`) remains allowed inside isolated contexts.
   - For `<a>` tags: records non-`http`/`https` schemes (`mailto:`, `tel:`, `javascript:`) and cross-origin external hosts in `unclear_reason` without navigating.
2. **Event Listeners:** Hooks `dialog` (auto-dismiss & record), `download` (record suggested filename & cancel), `console` (`type == "error"`), `pageerror`, `request` (`fetch`/`xhr` path only), and `context.on("page")` (record new tab URL & close).
3. **Optional Setup Steps (`0–6`):** Executes safe `click`/`type` setup steps before capturing `before_state`; strips typed `"Form value "` diffs so live filters remain visible in `setup_diffs`.
4. **Idle-Noise Subtraction:** Captures DOM state twice `idle_sample_ms` apart (`450 ms` default) and runs `detect_idle_noise()` to ignore ticking clocks/UUIDs and spontaneous mutations.
5. **Action Execution Policies:**
   - `checkbox` / `radio` / `switch`: `click` (`interaction_type="toggle"`).
   - `select`: picks first enabled non-selected option (`interaction_type="select"`).
   - Safe text inputs (`text`, `search`, `email`, `url`, `tel`, `number`, `textarea`): `click` + `fill` with safe synthetic values (`"UIAutopsy test"`, `"audit@example.invalid"`, `"https://example.invalid"`, `"42"`, `"5550100"`) without auto-submitting forms (`interaction_type="type"`).
   - `button`, same-origin `link`, ARIA interactive roles: `click(timeout=5000)` (`interaction_type="click"`).
6. **Post-action Check:** Compares `guard.blocked_count` before/after to detect SSRF-blocked subresource requests or redirects (`blocked_request=True`). Isolated contexts always close in `finally`, including on `asyncio.CancelledError`.
7. **2-Try Confirmation:** Silent zero-diff actionable controls repeat once in a fresh isolated context before being classified `broken`.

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
