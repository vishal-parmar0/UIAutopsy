# Development Guide — UIAutopsy

Practical local setup and development workflow verified against `backend/requirements.txt`, `frontend/package.json`, `.env.example`, and `demo/README.md`.

## Table of Contents
1. [Prerequisites](#1-prerequisites)
2. [Environment Configuration](#2-environment-configuration)
3. [Backend Setup & Startup](#3-backend-setup--startup)
4. [Frontend Setup & Startup](#4-frontend-setup--startup)
5. [Standalone Demo Startup](#5-standalone-demo-startup)
6. [Running Verification Checks](#6-running-verification-checks)
7. [Development Gotchas](#7-development-gotchas)
8. [Related Documents](#8-related-documents)

---

## 1. Prerequisites

- **Python** `3.12+` (CI pins `3.12`; local `.venv` observed with Python `3.14`).
- **Node.js** `22+` and `npm` (CI pins `22`).
- **Playwright Chromium** binaries installed inside the backend virtual environment.
- **Google AI Studio API key** with Gemma 4 access (optional if testing only `/sample` or mocking in pytest; required for live scanning/auditing unless visitors supply BYOK keys).

---

## 2. Environment Configuration

Copy values from `.env.example` into gitignored local files (**never commit `.env` or `.env.local`**):

### `backend/.env`
```env
GEMINI_API_KEY=<GEMINI_API_KEY>
GEMMA_MODEL=gemma-4-26b-a4b-it
ACCESS_PASSWORD=<ACCESS_PASSWORD>
FRONTEND_ORIGIN=http://localhost:3000
ALLOW_LOCAL=true
PORT=8000
```
- `ACCESS_CODE` is also accepted as an alias and takes precedence over `ACCESS_PASSWORD` (`config.py`: `os.getenv("ACCESS_CODE") or os.getenv("ACCESS_PASSWORD")`).
- `GEMMA_MODEL` must be either `gemma-4-26b-a4b-it` or `gemma-4-31b-it`.
- `ALLOW_LOCAL=true` should **only** be set for local development so `localhost`/`127.0.0.1` target apps (such as `demo/`) can be scanned.
- Note: `.env.example` also lists `TRUST_PROXY_HEADERS=false`, but the current backend code does **not** read it yet (see [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)).

### `frontend/.env.local`
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```
*(If running the backend on an alternate port such as `8011`, update both `NEXT_PUBLIC_API_URL` and backend `FRONTEND_ORIGIN` accordingly.)*

---

## 3. Backend Setup & Startup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium

# Start FastAPI (single worker keeps MemoryStore + Chromium RAM bounded)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify health:
```bash
curl http://127.0.0.1:8000/health
# Optional Chromium screenshot probe:
curl "http://127.0.0.1:8000/health?probe=true"
```

---

## 4. Frontend Setup & Startup

```bash
cd frontend
npm ci
npm run dev
```
Default URL: `http://localhost:3000` (`/`, `/sample`, `/audit`).

---

## 5. Standalone Demo Startup

```bash
cd demo
python3 -m http.server 4000 --bind 127.0.0.1
```
Open `http://127.0.0.1:4000/` or target:
- Broken demo (4 planted bugs): `http://127.0.0.1:4000/broken/index.html`
- Fixed demo (clean reference): `http://127.0.0.1:4000/fixed/index.html`
- Reference mockup screenshot to upload: `demo/design.png`

---

## 6. Running Verification Checks

Matches `.github/workflows/ci.yml`:
```bash
# Backend pytest suite (82 tests across 14 modules)
cd backend && PYTHONPATH=. .venv/bin/pytest -v

# Frontend TypeScript check + production build
cd frontend && npm run lint && npm run build
```

---

## 7. Development Gotchas

1. **`uvicorn --reload` does NOT watch `.env`:** Restart the Uvicorn process after changing `backend/.env`.
2. **Port conflicts:** If ports `8000`/`3000`/`4000` are already occupied locally, select alternate ports (for example, `8011`/`3011`/`4011`) and update both `NEXT_PUBLIC_API_URL` and `FRONTEND_ORIGIN` to match.
3. **Browser restart wipes memory:** Restarting FastAPI wipes `MemoryStore` and generates a new `owner_secret`, expiring active scans/audits and returning `404` on old image URLs.
4. **No hot-shared state across workers:** Never run `--workers > 1` locally or in production with the current `MemoryStore`.
5. **Gemma 4 live demand spikes:** Live API calls may transiently return `503`/`504`. The backend fails over `26b` ↔ `31b` and applies deterministic code-evidence fallback where possible.

---

## 8. Related Documents

- [PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md)
- [TESTING_STRATEGY.md](./TESTING_STRATEGY.md)
- [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md)
- [ERROR_HANDLING.md](./ERROR_HANDLING.md)
