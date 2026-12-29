# UIAutopsy

AI-powered live browser UI diagnostic platform powered strictly by **Google Gemma 4**.

UIAutopsy will open a user-provided web application in headless Chromium, discover visible interactive controls, click each control in an isolated browser context, capture before/after visual and runtime evidence, and evaluate whether controls behave as expected — reporting honest **"N of M tested controls passed"** verdicts across **Works**, **Broken**, **Unclear**, and **Not found**.

> **Current Status:** **Phases 1–7 Implemented (Through Control Testing & Gemma 4 AI Integration).**
> Landing page (`/`), offline sample report (`/sample`), minimal live audit console (`/audit`), SSRF-hardened Playwright Chromium discovery & isolated control testing, deterministic state diffing & verdicts, separate Google Gemma 4 AI explanations/reviews, scan/audit APIs (`9` mounted routes), Docker config, CI workflow, and the standalone TaskBoard `demo/` app are in place.
> Full React Flow canvas polish (Phase 9), `/fixes` & `/chat` (Phase 10), and final report export/deployment polish (Phases 8/11–12) are not yet implemented.

---

## Technology Stack

Exact pinned versions per [docs/TECH_STACK.md](docs/TECH_STACK.md):

- **Frontend:** Next.js `16.5.3` (App Router), React `19.3.1`, React DOM `19.3.1`, TypeScript `5.9.3`, `@xyflow/react` `13.1.0`, CSS Modules & CSS Custom Properties (no Tailwind/UI kits). Node.js `22` in CI.
- **Backend:** Python `3.12` (CI), FastAPI `0.169.0`, Pydantic `2.14.4`, Uvicorn `0.58.0` (`--workers 1`), Playwright `1.66.1`, Pillow `13.0.0`, `python-multipart` `0.0.37`, `python-dotenv` `1.2.5`, `google-genai` `3.12.0`.
- **AI Model Policy:** Strictly **Gemma 4 only** — `gemma-4-26b-a4b-it` (default) and `gemma-4-31b-it` (failover/override). No Gemini or third-party LLM providers.
- **Testing:** `pytest` `9.2.0`, `pytest-asyncio` `1.5.0`, `httpx` `0.29.0`.
- **Container:** `mcr.microsoft.com/playwright/python:v1.66.1-noble`.

---

## Project Structure

```text
UIAutopsy/
├── .github/workflows/ci.yml   # Separate backend (Py 3.12) & frontend (Node 22) jobs
├── .env.example               # Safe configuration template (no secrets)
├── .gitignore
├── DEPLOY.md                  # Planned deployment guide (not yet deployed)
├── README.md
├── docs/                      # Complete product, architecture & design specifications
├── demo/                      # Standalone static TaskBoard target app (broken vs fixed)
├── backend/                   # FastAPI foundation, Docker config & pytest suite
└── frontend/                  # Minimal Next.js App Router foundation
```

---

## Local Setup

### 1. Environment Configuration

Copy the documented variables from [`.env.example`](.env.example):

- Backend: create `backend/.env` (gitignored) and set `GEMMA_MODEL`, `FRONTEND_ORIGIN`, `ALLOW_LOCAL=true` (local dev only), `PORT=8000`, and optional `GEMINI_API_KEY` / `ACCESS_CODE`.
- Frontend: create `frontend/.env.local` (gitignored) with `NEXT_PUBLIC_API_URL=http://localhost:8000`.

Never commit `.env`, `.env.local`, or place backend secrets inside `NEXT_PUBLIC_*` variables.

### 2. Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Start server (single worker required for planned in-process MemoryStore)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify liveness:

```bash
curl http://127.0.0.1:8000/health
```

`GET /health` reports live Chromium readiness (`browser_ready`), and `GET /health?probe=true` runs a local isolated screenshot probe.

### 3. Frontend (Next.js)

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000`.

### 4. Standalone TaskBoard Demo

```bash
cd demo
python3 -m http.server 4000 --bind 127.0.0.1
```

Open `http://127.0.0.1:4000/` for links to:
- `broken/index.html` — 4 intentionally broken controls.
- `fixed/index.html` — working reference implementation.

See [demo/README.md](demo/README.md). *(Note: `demo/design.png` is pending Phase 2 visual assets.)*

---

## Testing & Verification

```bash
# Backend tests
cd backend && PYTHONPATH=. .venv/bin/pytest -v

# Frontend TypeScript check & production build
cd frontend && npm run lint && npm run build
```

---

## Documentation

Start at [docs/README.md](docs/README.md) for the complete product, architecture, security, API, design system, and diagram index. See [DEPLOY.md](DEPLOY.md) for planned deployment details.
