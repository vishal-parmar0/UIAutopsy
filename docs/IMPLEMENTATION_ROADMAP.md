# Implementation Roadmap — UIAutopsy

> **Scope Note:** Phased engineering roadmap describing recommended hardening, modularization, and future capabilities. No speculative timelines or release dates are assumed.

## Table of Contents
1. [Phase 0: Foundation & Guardrails](#phase-0-foundation--guardrails)
2. [Phase 1: Core Backend Engine (MVP)](#phase-1-core-backend-engine-mvp)
3. [Phase 2: Frontend Core & Offline Sample (MVP)](#phase-2-frontend-core--offline-sample-mvp)
4. [Phase 3: Interactive Audit Workspace (MVP)](#phase-3-interactive-audit-workspace-mvp)
5. [Phase 4: Hardening & Fix Known Issues](#phase-4-hardening--fix-known-issues)
6. [Phase 5: Quality, Testing & Release](#phase-5-quality-testing--release)
7. [Phase 6: Post-MVP Future Scope](#phase-6-post-mvp-future-scope)
8. [Dependency Flow](#8-dependency-flow)
9. [Related Documents](#9-related-documents)

---

## Phase 0: Foundation & Guardrails
- Standardize `.gitignore`, `.env.example` (matching implemented variables), CI (`.github/workflows/ci.yml`), Python `3.12`, Node `22`, ESLint/Prettier, Ruff/Mypy.
- Pin `playwright` version equal to Docker image tag (`mcr.microsoft.com/playwright/python:vX.Y.Z-noble`).
- Implement `config.py` with strict `ALLOWED_GEMMA_MODELS = ("gemma-4-26b-a4b-it", "gemma-4-31b-it")`.

## Phase 1: Core Backend Engine (MVP)
1. **Security & Store:** `security.py` (SSRF, DNS, constant-time code compare, HMAC `owner_hash` failing closed on empty hashes, `RateLimiter` with optional `TRUST_PROXY_HEADERS`) + `store.py` (drop raw image bytes from `ScanRecord` RAM once saved to disk; periodic TTL sweep).
2. **Browser Automation:** `browser/collect.py`, `state.py` (with secret/JWT redaction & unique control keys), `run.py` (singleton Chromium, isolated contexts, SSRF route interception, slices, offset wrap, idle-noise subtraction, setup steps).
3. **AI & Judge Modules:** `gemma/prompts.py`, `parse.py` (`DesignMismatchError`), `client.py` (retries, `26b` ↔ `31b` failover, minimal thinking, 768px resize), `judge/rules.py` (`expects_no_change`, `evaluate_code_evidence_match`), `judge/verdict.py`.
4. **FastAPI Routes:** Split routes into clean APIRouters (`health.py`, `scans.py`, `audits.py`, `assist.py`) implementing all 11 documented endpoints with shared concurrency semaphore covering `/scan`, `/scans`, `/audits`, and `/retest`.
5. **Standalone Demo:** Keep `demo/` cleanly outside `frontend/`.

## Phase 2: Frontend Core & Offline Sample (MVP)
- Design tokens (`globals.css`), fonts (`Kanit`, `Spline Sans Mono`), `ThemeToggle`, `Icons`, `LandingMotion`, `LoadingDots`.
- Landing page (`/`) and `/sample` (with corrected standalone demo text instead of `/demo/broken`).
- Typed `lib/types.ts`, `lib/api.ts` (remove unused sync helpers if unneeded), `lib/ReportExport.ts`.

## Phase 3: Interactive Audit Workspace (MVP)
- Decompose `/audit` into modular feature folders (`hooks/useScanJob`, `hooks/useAuditRunner`, `hooks/useHistory`, `components/workspace/HistoryDrawer`, `SettingsDrawer`, `ExportMenu`, `ControlToolbar`, `LightBox`) — targeting `< 400` lines per file.
- Preserve React Flow canvas, `DotGridLayer`, `CanvasControls`, `AuditSetupNodes`, `ControlCardNode`, `DetailPanel` (split by tab), `BottomInputBar`, `AccessModal`, `AuthImage`, and mobile `.mobileScroll` list view.
- Add desktop flat list/table view toggle alongside React Flow and global "Gemma 4 fallback active" banner.

## Phase 4: Hardening & Fix Known Issues
- Resolve KI-01 (`TRUST_PROXY_HEADERS`), KI-02 (scan concurrency guard), KI-03 (`/demo/broken` drift), KI-04 (fail-closed `check_owner_hash`), KI-06 (optional screenshot-embedded HTML export).
- Add security headers (`CSP`, `X-Content-Type-Options`, `Referrer-Policy`) and server-side HTTPS check for BYOK.
- Evaluate DNS pinning / egress firewall to close DNS rebinding TOCTOU.
- Add full modal focus trapping & `Escape` handling.

## Phase 5: Quality, Testing & Release
- Expand backend pytest suite (covering `TRUST_PROXY_HEADERS`, scan concurrency guard, fail-closed `owner_hash`).
- Add Vitest + Testing Library unit tests for frontend components/exports.
- Add Playwright UI E2E tests against mocked FastAPI + live local `demo/` checks.
- Verify `390×844` mobile screenshots, Dark & Light WCAG AA contrast, and container deployment (`GET /health?probe=true`).

## Phase 6: Post-MVP Future Scope
- Optional Postgres + Object Storage + Redis queue (see [DATABASE_DESIGN.md](./DATABASE_DESIGN.md)) if multi-worker scale or persistent accounts are needed.
- Multi-page crawling, authenticated target sessions, mobile viewport target emulation, Firefox/WebKit cross-browser runs, PDF export, visual diff slider.

---

## 8. Dependency Flow

```mermaid
flowchart LR
    P0["Phase 0: Foundation"] --> P1["Phase 1: Backend MVP"]
    P0 --> P2["Phase 2: Frontend Core & Sample"]
    P1 --> P3["Phase 3: Audit Workspace"]
    P2 --> P3
    P3 --> P4["Phase 4: Hardening"]
    P4 --> P5["Phase 5: QA & Release"]
    P5 --> P6["Phase 6: Post-MVP Scale"]
```

---

## 9. Related Documents

- [PRD.md](./PRD.md)
- [DEVELOPMENT_TASKS.md](./DEVELOPMENT_TASKS.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [DECISION_LOG.md](./DECISION_LOG.md)
