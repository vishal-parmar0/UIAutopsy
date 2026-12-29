# System Architecture — UIAutopsy

> **Architectural Baseline:** Documents the **actual current codebase** (`backend/`, `frontend/`, `demo/`) with zero database and a single-worker FastAPI + Playwright runtime. See [diagrams/system-architecture.md](./diagrams/system-architecture.md) and [diagrams/component-relationships.md](./diagrams/component-relationships.md).

## Table of Contents
1. [High-Level Architecture](#1-high-level-architecture)
2. [Frontend Architecture](#2-frontend-architecture)
3. [Backend Architecture](#3-backend-architecture)
4. [Browser Automation Architecture](#4-browser-automation-architecture)
5. [AI Integration Architecture](#5-ai-integration-architecture)
6. [End-to-End Data Flow](#6-end-to-end-data-flow)
7. [Component Responsibilities](#7-component-responsibilities)
8. [External Integrations](#8-external-integrations)
9. [Security Boundaries](#9-security-boundaries)
10. [Related Documents](#10-related-documents)

---

## 1. High-Level Architecture

UIAutopsy uses a decoupled **Next.js 16 frontend** + **FastAPI Python backend** topology, plus a **standalone static demo** (`demo/`):

- **Frontend (`frontend/`):** Next.js App Router (`16.5.3`), React `19.3.1`, TypeScript `5.9.3`, `@xyflow/react` `13.1.0`, CSS Modules. Stateless relative to user accounts; communicates with the backend exclusively via REST/multipart requests using `NEXT_PUBLIC_API_URL`.
- **Backend (`backend/`):** Single-worker (`--workers 1`) FastAPI `0.169.0` server running under Uvicorn `0.58.0`. Holds one persistent headless Chromium instance (`BrowserManager`), an in-memory run store (`MemoryStore`) paired with temporary PNG storage on disk (`$TMPDIR/uiautopsy/<run_id>/`), an SSRF/HMAC/rate-limit guard (`security.py`), deterministic verdict logic (`judge/`), and a Gemma-4-only AI client (`gemma/`).
- **Standalone Demo (`demo/`):** Independent HTML/JS static apps (`broken/` with 4 planted bugs, `fixed/` clean reference, `design.png`). Served separately (e.g., port `4011` locally) so it is decoupled from the Next.js build.

---

## 2. Frontend Architecture

| Layer | Files | Responsibility |
|---|---|---|
| Routes | `app/page.tsx`, `app/sample/page.tsx`, `app/audit/page.tsx` | Landing, offline sample report, interactive canvas workspace |
| Styling | `app/globals.css`, `app/landing.module.css`, `app/sample/sample.module.css`, `components/workspace/workspace.module.css` | 3D Halftone Dark/Light design tokens, CSS Modules |
| API Client | `lib/api.ts`, `lib/types.ts` | Typed `fetch` wrapper, `ApiError`, HTTPS BYOK transport guard, auth headers |
| Export | `lib/ReportExport.ts` | JSON download, text-only HTML export, fix prompt formatting |
| Workspace Shell | `WorkspaceTopNav`, `WorkspaceSidebar`, `CanvasControls`, `DotGridLayer`, `BottomInputBar`, `DetailPanel`, `AccessModal` | React Flow canvas HUD, inspection drawer, chat dock, auth prompt |
| Canvas Nodes | `AuditSetupNodes.tsx`, `ControlCardNode.tsx` | Setup/progress/snapshot/slice/missing cards and numbered control cards |
| Utilities | `AuthImage.tsx`, `ThemeToggle.tsx`, `LandingMotion.tsx`, `LoadingDots.tsx`, `Icons.tsx` | Protected blob image cache (max 160), theme persistence, scroll progress, inline SVGs |

- **State Management:** React hooks inside `frontend/app/audit/page.tsx` (2,641 lines — monolith noted in [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)). No Redux, Zustand, or React Query.
- **Polling Loops:**
  - Async scan jobs (`GET /scans/{id}`): initial delay `350 ms`, then every `600 ms`.
  - Active audits (`GET /audits/{id}`): every `1,500 ms` while `state` is `"queued"` or `"running"`.
- **Client Persistence:**
  - `localStorage["uiautopsy_theme_v1"]` — `"dark"` or `"light"`.
  - `localStorage["uiautopsy_history_v1"]` — up to 15 completed audit snapshots, 1-hour TTL.
  - Active credentials (`auth`) — **React RAM only** (cleared on tab reload).

---

## 3. Backend Architecture

Created via the factory function `create_app()` in `backend/app/main.py` (1,855 lines) so tests can inject fake `BrowserManager`, `GemmaClient`, and `MemoryStore` instances cleanly.

- **Lifespan Hook:** Launches headless Chromium on FastAPI startup (`browser.start()`) and closes it cleanly on shutdown (`browser.stop()`).
- **Middleware & Handlers:**
  - `CORSMiddleware` configured from comma-separated `FRONTEND_ORIGIN` (trailing slashes stripped), `allow_credentials=False`, methods `GET, POST, OPTIONS`, headers `Content-Type, X-Access-Password, X-Access-Code, X-User-Gemma-Key`.
  - Custom JSON error envelope (`{"error": {"code": "...", "message": "..."}}`) for `HTTPException` and `RequestValidationError`.
- **Concurrency Model:**
  - One process (`--workers 1`), `asyncio` event loop.
  - Background `asyncio.Task` for async scans (`POST /scans`) and audits (`POST /audits`).
  - `MemoryStore.try_acquire_audit_slot()` enforces **1 active audit or re-audit at a time** (returns `503 busy` otherwise).
  - Note: `/scan` and `/scans` do **not** currently acquire the slot (gap documented in [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)).

---

## 4. Browser Automation Architecture

Encapsulated in `backend/app/browser/`:
- `run.py` (`BrowserManager`): Singleton Chromium instance; creates a fresh isolated `BrowserContext` per scan or per control attempt with `service_workers="block"`, `ignore_https_errors=False`, `1280×720` viewport, and `context.route("**/*", route_handler)` enforcing `validate_url()` on every sub-request/redirect.
- `collect.py` (`COLLECT_CONTROLS_JS`, `parse_collected_controls`): Discovers visible interactive elements, sorts/slices up to `MAX_CONTROLS = 30`, wraps out-of-range `batch_offset` to `0` (`offset_reset=True`).
- `state.py` (`CAPTURE_STATE_JS`, `compute_state_diff`, `detect_idle_noise`, `draw_control_outline`): Captures DOM text, visibility, ARIA attributes, styles, forms, redacted `localStorage` values, dialogs, downloads, new tabs, XHR/fetch requests, console/page errors; subtracts idle clock/carousel noise; draws Pillow bounding boxes (`#id`).

See [BROWSER_AUTOMATION.md](./BROWSER_AUTOMATION.md).

---

## 5. AI Integration Architecture

Encapsulated in `backend/app/gemma/`:
- `client.py` (`GemmaClient`): Enforces `ALLOWED_GEMMA_MODELS = ("gemma-4-26b-a4b-it", "gemma-4-31b-it")`. Uses `google-genai` SDK with `ThinkingConfig(thinking_level=ThinkingLevel.MINIMAL)`, `temperature=0.0`, `REQUEST_TIMEOUT_MS=20000`, and JPEG resizing (`max_width=768`, `quality=72`).
- `prompts.py`: Structured instructions for `understand()` (including startup design-vs-URL mismatch check), `judge()`, `suggest_fix()`, `chat()`, and repair prompts, using `_dump_bounded_json()` to keep serialized context valid JSON.
- `parse.py`: Strict JSON parsing, control ID filtering, `DesignMismatchError` raising on high/medium mismatch confidence, and `cause_is_guess` enforcement.

Paired with `backend/app/judge/`:
- `rules.py`: Fallback plans, code-only dead-button verdicts, `expects_no_change()`, and `evaluate_code_evidence_match()` (invoked only when both Gemma 4 models return `503`/`504`).
- `verdict.py`: Maps Gemma judgement(s) + repeat rule (`does_not_match` repeated once; disagreement → `unclear`).

See [AI_INTEGRATION.md](./AI_INTEGRATION.md).

---

## 6. End-to-End Data Flow

1. User uploads URL + 1–5 design images + optional requirements/section/offset from `/audit`.
2. Backend validates URL (SSRF/DNS), images (Pillow + size limits), auth header, and rate limit.
3. Chromium opens target page, captures viewport slices (`Top`/`Middle`/`Bottom`), collects up to 30 controls.
4. Gemma 4 `understand()` validates screenshot-vs-URL match, produces plans and missing-from-page items.
5. On mismatch (`high`/`medium`), temp files are deleted and request fails before returning overlays.
6. Otherwise PNGs are written to `$TMPDIR/uiautopsy/<scan_id>/` and `ScanRecord` is stored in memory (1h TTL).
7. User selects controls, edits overrides, and starts `POST /audits`.
8. Each control executes in a fresh `BrowserContext`; dead controls repeat once; changed screens go to Gemma 4 (with failover & code-evidence fallback).
9. Results/PNGs are served to the owner via HMAC-verified `owner_hash` and saved client-side in `uiautopsy_history_v1`.

See [diagrams/data-flow.md](./diagrams/data-flow.md) and [diagrams/frontend-backend-communication.md](./diagrams/frontend-backend-communication.md).

---

## 7. Component Responsibilities

| Module | Path | Primary Responsibility |
|---|---|---|
| Config & Constants | `backend/app/config.py` | Env loading, model allowlist, upload/timeout/rate constants |
| Schemas | `backend/app/models.py` | Pydantic v2 request/response/domain models |
| Security | `backend/app/security.py` | SSRF URL validation, HMAC owner hashing, constant-time code compare, filename regex, `RateLimiter` |
| Ephemeral Store | `backend/app/store.py` | Thread-safe dicts, temp PNG read/write, single audit slot, 1h TTL cleanup |
| API Orchestrator | `backend/app/main.py` | 11 FastAPI routes, auth dependencies, async scan/audit/cancel/retest tasks |
| Browser Manager | `backend/app/browser/run.py` | Chromium lifecycle, safe context routing, slices, setup steps, action runner |
| Control Collector | `backend/app/browser/collect.py` | In-page JS interactive control discovery and pagination slice/wrap |
| State Diffing | `backend/app/browser/state.py` | DOM/CSS/storage capture, secret redaction, noise filtering, outline drawing |
| Gemma Client | `backend/app/gemma/client.py` | Gemma 4 SDK calls, retries, `26b` ↔ `31b` failover, repair loop, image resize |
| Prompts & Parser | `backend/app/gemma/prompts.py`, `parse.py` | Prompt templates, bounded JSON, strict parsing, `DesignMismatchError` |
| Judge Engine | `backend/app/judge/rules.py`, `verdict.py` | Dead-control rules, `expects_no_change`, `evaluate_code_evidence_match`, repeat logic |

---

## 8. External Integrations

- **Google GenAI API** (`google-genai==3.12.0`): HTTPS calls strictly to `gemma-4-26b-a4b-it` and `gemma-4-31b-it` using either server `GEMINI_API_KEY` or visitor `X-User-Gemma-Key`.
- **Target Websites:** Accessed directly by headless Chromium over HTTP/HTTPS subject to SSRF guards.
- No payment gateways, email providers, analytics SDKs, databases, or third-party auth providers exist.

---

## 9. Security Boundaries

1. **Browser Client ↔ Backend API:** CORS allowlist, per-IP rate limiting, access code or BYOK key headers, HTTPS required client-side for BYOK keys off localhost.
2. **Backend API ↔ Target Website (Untrusted):** URL scheme/credential/DNS/IP blocking, Playwright `service_workers="block"`, per-request `route("**/*")` SSRF interception, isolated `BrowserContext` per attempt, `localStorage` secret redaction before sending diffs to Gemma 4.
3. **Backend API ↔ Google GenAI:** Model allowlist enforced in `Settings` and `GemmaClient`; untrusted page strings/images labeled as `"data only"`; user BYOK key never logged, stored, or reused across owners.
4. **Cross-Tenant Boundary:** Per-process random 32-byte `owner_secret` computes HMAC-SHA256 `owner_hash` for every scan, job, audit, and image lookup.

See [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md).

---

## 10. Related Documents

- [TECH_STACK.md](./TECH_STACK.md)
- [DATABASE_DESIGN.md](./DATABASE_DESIGN.md)
- [API_SPECIFICATION.md](./API_SPECIFICATION.md)
- [BROWSER_AUTOMATION.md](./BROWSER_AUTOMATION.md)
- [AI_INTEGRATION.md](./AI_INTEGRATION.md)
- [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md)
- [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md)
