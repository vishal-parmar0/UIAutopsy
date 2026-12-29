# UIAutopsy

AI-powered live browser UI diagnostic platform powered strictly by **Google Gemma 4**.

UIAutopsy opens a user-provided web application in headless Chromium, discovers visible interactive controls, tests each control in an isolated browser context, captures before/after visual and runtime evidence, evaluates deterministic verdicts, and uses **Google Gemma 4** to explain results, suggest fixes, and power contextual chat — always reporting honest **"N of M tested controls passed"** totals across **Works**, **Broken**, **Unclear**, and **Not found**.

> **Current Status:** **Phases 1–12 Implemented (Production-Preparation Ready).**
> Landing page (`/`), offline refreshed sample report (`/sample`), full `@xyflow/react` audit workspace (`/audit`), all `11` FastAPI endpoints (`/health`, `/scan`, `/scans`, `/scans/{id}`, `/audits`, `/audits/{id}`, `/audits/{id}/cancel`, `/audits/{id}/retest`, `/audits/{run_id}/images/{name}`, `/fixes`, `/chat`), security hardening & CSP headers, Docker configuration, CI workflow, standalone TaskBoard `demo/` app, JSON/text-only HTML/fix-prompt exports, and unit + E2E test suites are complete.
> **Not yet deployed**; live Gemma 4 API calls remain unverified without a real `GEMINI_API_KEY`, and Docker image build requires a host with Docker installed.

---

## Features

- **Landing page (`/`):** 3D Halftone editorial-pixel showcase with Dark & Light themes.
- **Offline sample report (`/sample`):** Real Chromium audit capture of `demo/broken/index.html` (`17` controls found, `6` tested, `2` works, `4` broken), verdict filters, screenshot lightbox (`Escape` close), canonical fix prompt copy, **zero backend API calls**.
- **Interactive audit workspace (`/audit`):**
  - `@xyflow/react` pan/zoom canvas (`minZoom=0.25`, `maxZoom=2`, `fitView`, `MiniMap`, synchronized cursor-lit halftone dot grid).
  - Three draggable setup cards: **Target** (URL validation, permission check, RAM-only auth), **Design** (1–5 PNG/JPEG uploads with preview/remove/size caps), **Scan** (`full`/`top`/`middle`/`bottom`, `batch_offset`).
  - Live `600 ms` scan polling & `1,500 ms` audit polling, cancel with partial results preserved, single-control re-test.
  - 4-tab `DetailPanel` (**Overview**, **Evidence**, **Steps** 0–6 editable setup steps, **Fix**), expandable `BottomInputBar` chat dock (`POST /chat`), `AccessModal`, `SettingsDrawer` (Gemma 4 model allowlist selector), `HistoryDrawer` (`uiautopsy_history_v1`, max 15 entries, 1h TTL, zero credentials stored), `ExportMenu` (JSON, XSS-escaped text-only HTML, Copy fix prompt), screenshot lightbox.
  - Responsive layout: full canvas on desktop, compact controls on tablet, usable card-list + bottom navigation + `78dvh` bottom-sheet `DetailPanel` on `<= 768px`.
- **Deterministic + AI separation:** `deterministic_verdict` (`works`/`broken`/`unclear`/`not_found`) is never silently overwritten by Gemma 4; AI disagreements preserve the original verdict, record `disagreement_reason`, and badge `Review`.

---

## Technology Stack

Exact pinned versions per [docs/TECH_STACK.md](docs/TECH_STACK.md):

- **Frontend:** Next.js `16.5.3` (App Router), React `19.3.1`, React DOM `19.3.1`, TypeScript `5.9.3`, `@xyflow/react` `13.1.0`, CSS Modules & CSS Custom Properties (no Tailwind/UI kits). Node.js `22` in CI.
- **Backend:** Python `3.12` (CI), FastAPI `0.169.0`, Pydantic `2.14.4`, Uvicorn `0.58.0` (`--workers 1`), Playwright `1.66.1`, Pillow `13.0.0`, `python-multipart` `0.0.37`, `python-dotenv` `1.2.5`, `google-genai` `3.12.0`.
- **AI Model Policy:** Strictly **Gemma 4 only** — `gemma-4-26b-a4b-it` (default) and `gemma-4-31b-it` (override / `503`/`504` failover). No Gemini or third-party LLM providers.
- **Testing:** Backend `pytest` `9.2.0` + `pytest-asyncio` `1.5.0` + `httpx` `0.29.0`; Frontend `tsc` + Node built-in `node --test` + Playwright E2E script.
- **Container:** `mcr.microsoft.com/playwright/python:v1.66.1-noble`.

---

## Local Setup

### 1. Environment Variables

Copy values from [`.env.example`](.env.example):

- Backend (`backend/.env`, gitignored): `GEMMA_MODEL`, `FRONTEND_ORIGIN`, `ALLOW_LOCAL=true` (local dev only), `PORT=8000`, and optional `GEMINI_API_KEY` / `ACCESS_CODE`.
- Frontend (`frontend/.env.local`, gitignored): `NEXT_PUBLIC_API_URL=http://localhost:8000`.

Never commit `.env` files or place backend secrets inside `NEXT_PUBLIC_*`.

### 2. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium

# Single worker is required for in-process MemoryStore & slot locking
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Health & browser probe:
- `GET http://127.0.0.1:8000/health`
- `GET http://127.0.0.1:8000/health?probe=true`

### 3. Frontend

```bash
cd frontend
npm ci
npm run dev
```

Routes: `http://localhost:3000/`, `/sample`, `/audit`.

### 4. Standalone TaskBoard Demo

```bash
cd demo
python3 -m http.server 4000 --bind 127.0.0.1
```

Open `http://127.0.0.1:4000/` for `broken/index.html` (4 planted bugs) and `fixed/index.html` (all working).

---

## Verification Commands

```bash
# Backend full suite (all 11 routes, SSRF, Playwright discovery/testing, mocked Gemma 4)
cd backend && PYTHONPATH=. .venv/bin/pytest -v

# Frontend type check, unit tests, and production build
cd frontend && npm run lint && npm run test:unit && npm run build

# End-to-end Playwright verification (after frontend production build)
backend/.venv/bin/python frontend/tests/e2e/verify_app.py
```

---

## Deployment & Docs

See [DEPLOY.md](DEPLOY.md) for Vercel (frontend), Render/Railway Docker (backend), Chromium requirements, and production security checklist. Complete design and engineering specs live under [docs/README.md](docs/README.md).
