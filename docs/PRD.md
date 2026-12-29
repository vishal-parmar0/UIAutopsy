# Product Requirements Document (PRD) — UIAutopsy

> **Status Legend:** Every requirement distinguishes **Implemented & Working**, **Implemented (Incomplete)**, **Planned / Proposed**, or **Known Limitation**. All implementation claims are verified against the repository source code.

## Table of Contents
1. [Product Vision](#1-product-vision)
2. [Problem Statement](#2-problem-statement)
3. [Target Audience & User Personas](#3-target-audience--user-personas)
4. [Product Goals & Non-Goals](#4-product-goals--non-goals)
5. [Functional Requirements](#5-functional-requirements)
6. [Non-Functional Requirements](#6-non-functional-requirements)
7. [User Stories & Acceptance Criteria](#7-user-stories--acceptance-criteria)
8. [Product Scope (MVP vs Future)](#8-product-scope-mvp-vs-future)
9. [Future Roadmap](#9-future-roadmap)
10. [Success Metrics](#10-success-metrics)
11. [Related Documents](#11-related-documents)

---

## 1. Product Vision

UIAutopsy is an AI-powered web application functionality auditing platform. Given a live website URL and 1–5 design reference screenshots (PNG/JPEG), it opens the target in real headless Chromium, discovers visible interactive UI elements, clicks controls in isolated browser contexts, captures before/after visual and DOM evidence, and uses **Google Gemma 4** (`gemma-4-26b-a4b-it` or `gemma-4-31b-it`) to plan expected behavior, validate design-to-page alignment, judge whether visual/DOM changes match expectations, suggest fixes, and answer follow-up questions.

Reports are intentionally honest: they always display **"N of M tested controls passed"** with separate **Works**, **Broken**, **Unclear**, **Not found**, and **Skipped** totals rather than claiming an application "works completely."

---

## 2. Problem Statement

AI coding tools and rapid prototyping workflows generate polished interfaces quickly, yet frequently leave behind:
- Dead buttons (empty click handlers or unattached events).
- Broken forms, filters, or search actions that appear wired but fail silently.
- Controls that trigger the wrong row, wrong modal, or console/runtime errors.
- Features present in a design mockup that were never implemented on the live page.

Manual click-through testing across every control is tedious and error-prone, while pure DOM assertions miss visual regressions and pure screenshot comparisons cannot prove whether controls actually respond to interaction.

---

## 3. Target Audience & User Personas

| Persona | Profile | Primary Need |
|---|---|---|
| **Indie / Hackathon Builder** | Ships apps rapidly with AI coding tools, needs fast confidence before demos | Automated check for dead/mismatched buttons plus copyable fix prompts |
| **Frontend Engineer / QA Reviewer** | Reviews PR previews or staging builds | Visual before/after proof, DOM/storage/error diffs, editable expectations & re-audit |
| **Technical Product Evaluator** | Explores the tool without configuring keys or running targets | Read-only offline sample report (`/sample`) proving real verdicts with zero setup |

---

## 4. Product Goals & Non-Goals

### Current Goals (Implemented)
- Real headless Chromium control discovery and isolated clicking (not static HTML scraping).
- Design-to-URL mismatch screening at scan time before presenting overlays.
- Hybrid verification: deterministic code checks for dead controls, no-change expectations, and Gemma-outage fallbacks; **Gemma 4 only** for planning, visual judgement, fix suggestions, and chat.
- Zero-persistence privacy model: in-memory state + temp disk PNGs auto-wiped after 1 hour (`RUN_TTL_SECONDS = 3600`).
- Dual visitor access model: shared server access code (`ACCESS_CODE` / `ACCESS_PASSWORD`) or Bring-Your-Own-Key (`X-User-Gemma-Key`).

### Explicit Non-Goals (Current MVP)
- Multi-page crawling / site-wide spidering (single URL, single vertical batch of up to 30 controls per scan).
- Authenticated target app login flows (no credential vault for target apps).
- Persistent user accounts, team workspaces, or database history.
- Replacing Gemma 4 with Gemini or other LLM providers (explicitly forbidden by `ALLOWED_GEMMA_MODELS`).
- Running concurrent audits inside a single worker (hard-capped at 1 active audit slot to keep Chromium RAM low).

---

## 5. Functional Requirements

| ID | Requirement | Current Status | Source Verification |
|---|---|---|---|
| FR-01 | Accept target HTTP/HTTPS URL, 1–5 PNG/JPEG design images (max 5 MB each, 15 MB combined), optional requirements (max 2,000 chars), vertical page section (`full`/`top`/`middle`/`bottom`), and `batch_offset`. | Implemented & Working | `backend/app/main.py`, `backend/app/config.py` |
| FR-02 | Block private, loopback (unless `ALLOW_LOCAL=true`), link-local, multicast, reserved, unspecified, CGNAT, and cloud metadata IPs; reject credentialed URLs and non-HTTP(S) schemes. | Implemented & Working | `backend/app/security.py` |
| FR-03 | Discover up to 30 visible interactive controls per batch and capture up to 3 scrolled viewport slices (`Top`, `Middle`, `Bottom`). | Implemented & Working | `backend/app/browser/collect.py`, `backend/app/browser/run.py` |
| FR-04 | Screen uploaded design screenshots against the live page URL via Gemma 4; reject mismatched images with `422 design_mismatch` (sync) or `state="failed"` (async) before saving overlay PNGs. | Implemented & Working | `backend/app/gemma/prompts.py`, `parse.py`, `client.py`, `main.py` |
| FR-05 | Plan per-control purpose, expected behavior, optional setup steps (0–6), risky flags, and missing-from-page items via Gemma 4 (with fallback plans if Gemma is unavailable/unparseable). | Implemented & Working | `backend/app/gemma/client.py`, `backend/app/main.py` |
| FR-06 | Support async polled scanning (`POST /scans` + `GET /scans/{id}`) and sync scanning (`POST /scan`). | Implemented & Working | `backend/app/main.py`, `frontend/lib/api.ts` |
| FR-07 | Allow user review of discovered controls, search/status filtering, selection helpers (`All`, `Safe only`, `Deselect all`), and inline edits to purpose, expected behavior, and setup steps before running audit. | Implemented & Working | `frontend/app/audit/page.tsx`, `DetailPanel.tsx` |
| FR-08 | Execute selected controls in isolated fresh `BrowserContext` instances with idle-noise detection (450 ms double capture), setup step execution, before/after outlined PNGs, and DOM/CSS/storage/dialog/download/new-tab/network/error diffs. | Implemented & Working | `backend/app/browser/run.py`, `backend/app/browser/state.py` |
| FR-09 | Repeat dead controls and AI `does_not_match` verdicts once in a fresh context before marking `broken`; mark disagreements/blockers/timeouts as `unclear`. | Implemented & Working | `backend/app/main.py`, `backend/app/judge/verdict.py` |
| FR-10 | Fail over automatically between `gemma-4-26b-a4b-it` and `gemma-4-31b-it` on `503`/`504`, never on `401`/`403` or `429`. | Implemented & Working | `backend/app/gemma/client.py` |
| FR-11 | When both Gemma 4 models return `503`/`504`, apply deterministic code-evidence fallback (`evaluate_code_evidence_match`) explicitly labeled `decided_by="code"`. | Implemented & Working | `backend/app/judge/rules.py`, `backend/app/main.py` |
| FR-12 | Allow cancelling an active audit (`POST /audits/{id}/cancel`), preserving partial results and releasing the active audit slot. | Implemented & Working | `backend/app/main.py`, `backend/tests/test_cancel_audit.py` |
| FR-13 | Re-audit a single control (`POST /audits/{id}/retest`) with updated purpose, expected change, or setup steps (90 s timeout). | Implemented & Working | `backend/app/main.py`, `DetailPanel.tsx` |
| FR-14 | Generate structured fix plans (`POST /fixes`) supporting `single`, `all_broken`, and `general` modes with optional note, up to 2 images, and up to 3 code files (max 100 KB each). | Implemented & Working | `backend/app/main.py`, `backend/app/gemma/client.py` |
| FR-15 | Provide contextual Gemma 4 chat (`POST /chat`) with last 8 non-error turns, optional image/code attachments, and selected control context. | Implemented & Working | `backend/app/main.py`, `BottomInputBar.tsx` |
| FR-16 | Export audit results as JSON, text-only HTML, or copyable Markdown/text fix prompt. | Implemented & Working (HTML omits images) | `frontend/lib/ReportExport.ts` |
| FR-17 | Provide offline sample report (`/sample`) with 13 saved PNGs and zero API calls. | Implemented & Working (URL label references old `/demo/broken`) | `frontend/app/sample/page.tsx`, `frontend/lib/sampleReport.json` |
| FR-18 | Store up to 15 completed audit snapshots in browser `localStorage` (`uiautopsy_history_v1`, 1-hour TTL) and theme preference (`uiautopsy_theme_v1`). | Implemented & Working | `frontend/app/audit/page.tsx`, `ThemeToggle.tsx` |
| FR-19 | Protect `/scan` and `/scans` with concurrency slot limiting and trusted reverse-proxy header IP extraction (`TRUST_PROXY_HEADERS`). | Planned / Not Implemented (`.env.example` lists flag only) | See `KNOWN_ISSUES.md` |
| FR-20 | Persistent database, user accounts, scheduled regression audits, multi-page crawling. | Planned / Future Scope | See `DATABASE_DESIGN.md` |

---

## 6. Non-Functional Requirements

- **Security:** Constant-time access code check (`hmac.compare_digest`), per-process HMAC-SHA256 `owner_hash` isolation, strict image filename regex (`SAFE_IMAGE_NAME_RE`), CORS origin allowlist (`FRONTEND_ORIGIN`), `localStorage` secret/JWT redaction in DOM diffs, HTTPS enforced client-side for BYOK keys outside localhost.
- **Reliability & Timeouts:** `REQUEST_TIMEOUT_MS = 20000` per Gemma call, `AUDIT_TIMEOUT_SECONDS = 480` per audit, 90 s per re-audit, `SETTLE_MAX_MS = 5000` after interaction, `25000` ms navigation timeout, `RATE_LIMIT_REQUESTS = 30` / 60 s (writes) and `max(rate*8, 240)` / 60 s (reads).
- **Performance & Memory:** Single Chromium process reused across requests; fresh `BrowserContext` closed in `finally` blocks; images resized to max width `768px` JPEG quality `72` before sending to Gemma 4; Uvicorn `--workers 1`; `AuthImage` blob cache capped at `160` entries.
- **Accessibility & UX:** Status verdicts always pair icon + text label + color (never color alone); reduced-motion support in `LandingMotion.tsx`; dark/light theme toggle; `aria-label` and `role="status"` usage on core controls.
- **Privacy & Retention:** `RUN_TTL_SECONDS = 3600` (1 hour) across server memory, temp disk images, and browser history snapshots. Visitor API keys live strictly in React RAM and request headers — never written to disk, `localStorage`, or logs.

---

## 7. User Stories & Acceptance Criteria

1. **US-1 (Scan with mismatch guard):** As a developer, when I accidentally upload the wrong screenshot for a URL, I want UIAutopsy to reject it at scan time so I do not waste time reviewing misleading overlays.
   - *AC:* High- or medium-confidence mismatch deletes temp run files and returns `422 design_mismatch` (`/scan`) or `state="failed"` (`/scans`) without returning control overlays.
2. **US-2 (Hybrid verification):** As a QA reviewer, I want dead buttons flagged twice by code and changed buttons checked by Gemma 4 (with honest code-evidence fallback during `503`/`504` spikes) so every verdict states its evidence and decider.
   - *AC:* Zero-diff controls (without setup diffs or no-change expectation) repeat once and return `broken`, `decided_by="code"`, `tries=2`. AI `does_not_match` repeats once; disagreement yields `unclear`.
3. **US-3 (Custom expectations & setup steps):** As a developer testing an unclear control, I want to edit its purpose, expected behavior, and setup steps (0–6) and re-audit just that control.
   - *AC:* `POST /audits/{id}/retest` accepts overrides, runs within 90 s, replaces only that control's result/plan, and recomputes `totals`.
4. **US-4 (Offline exploration):** As a judge or visitor without a key, I want to open `/sample` and inspect real results and screenshots with zero backend calls.
   - *AC:* `/sample` renders `sampleReport.json` + `/sample/*.png` strictly client-side with filtering and copyable fix prompt.
5. **US-5 (Safe visitor BYOK):** As a visitor using my own Gemma API key, I want assurance it is never persisted, logged, or used to view another user's runs.
   - *AC:* Non-localhost BYOK rejects plain HTTP; server computes HMAC `owner_hash`; mismatched owner returns `403 owner_mismatch`.

---

## 8. Product Scope (MVP vs Future)

- **Current MVP Scope (Implemented):** Single-page scanning (max 30 controls/batch, vertical band & offset pagination), 1–5 design image comparison, single-worker Chromium execution, Gemma 4 planning/judging/fix/chat, code-evidence fallback, cancel, re-audit, offline sample report, JSON/HTML/prompt export, dark/light halftone UI.
- **Deferred / Future Scope:** Persistent DB, multi-user accounts, proxy-aware rate limiting, screenshot-embedded HTML/PDF export, multi-page crawling, authenticated target testing, modularized frontend workspace, concurrent audit queue.

---

## 9. Future Roadmap

See [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) for the phased roadmap and [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md) for UI/UX enhancements. High-level milestones:
1. **Hardening & Hygiene:** Implement `TRUST_PROXY_HEADERS`, slot guard on `/scan`/`/scans`, DNS-pinning mitigation, update stale `/demo/broken` sample text.
2. **Modularization & Quality:** Split `frontend/app/audit/page.tsx` (2,641 lines) and `workspace.module.css` (2,824 lines); add frontend E2E tests.
3. **Persistence & Scale (Optional Future):** Postgres/SQLite metadata, object storage for screenshots, Redis job queue, multi-worker browser pool.
4. **Richer Auditing:** Screenshot-embedded HTML/PDF reports, multi-page flows, authenticated session injection (explicit user opt-in).

---

## 10. Success Metrics

> [!NOTE]
> No analytics or telemetry SDK exists in the repository; metrics below are **proposed evaluation criteria**, not tracked production figures.

- **Detection Accuracy:** 100% recall on the 4 planted bugs in `demo/broken/` and 0 false positives on `demo/fixed/` (requires live validation when Gemma 4 API is healthy).
- **Mismatch Catch Rate:** Rejects unrelated design-vs-URL pairs before emitting overlays (`test_design_mismatch.py` covers unit/API behavior).
- **Transparency:** Every report displays honest `N of M` counts; zero silent model switches outside Gemma 4.
- **Reliability:** `82/82` backend tests passing in CI; clean `tsc --noEmit` and `next build`.
- **Startup & Footprint:** Single Chromium instance stays runnable inside a single backend container worker (`--workers 1`).

---

## 11. Related Documents

- [PRODUCT_OVERVIEW.md](./PRODUCT_OVERVIEW.md)
- [FEATURE_SPECIFICATION.md](./FEATURE_SPECIFICATION.md)
- [USER_FLOWS.md](./USER_FLOWS.md)
- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md)
- [REQUIREMENTS_TRACEABILITY.md](./REQUIREMENTS_TRACEABILITY.md)
