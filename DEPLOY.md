# Deployment Guide — UIAutopsy

> **Status:** Planned deployment architecture only. **UIAutopsy is not deployed yet** (currently at Phase 1 foundation). Do not deploy until full security, browser automation, AI integration, and testing phases are completed.

---

## Planned Topology

- **Frontend:** [Vercel](https://vercel.com) (or any Node.js `22+` host running Next.js `16.5.3`).
- **Backend:** Container host supporting Docker and sufficient RAM for headless Chromium (e.g., Render or Railway), built from [`backend/Dockerfile`](backend/Dockerfile).
- **Standalone Demo (`demo/`):** Host separately as a static site if a public live target is desired. Never bundle `demo/` inside `frontend/public/`.

---

## Frontend Deployment (Vercel)

- **Root directory:** `frontend`
- **Install command:** `npm ci`
- **Build command:** `npm run build`
- **Environment variables:**
  - `NEXT_PUBLIC_API_URL=https://<your-backend-host>` (must use `https://` in production so BYOK transport checks in Phase 3+ pass).

Never place `GEMINI_API_KEY`, `ACCESS_CODE`, or `ACCESS_PASSWORD` in frontend environment variables.

---

## Backend Deployment (Render / Railway via Docker)

- **Dockerfile:** `backend/Dockerfile`
- **Base image:** `mcr.microsoft.com/playwright/python:v1.66.1-noble` (exact version match with `playwright==1.66.1` in `backend/requirements.txt`).
- **Process command:** `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1`
  - `--workers 1` is mandatory once in-process `MemoryStore`, rate limiting, and active audit slot locking are added in Phase 3+.
- **Required / supported environment variables:**

| Variable | Required in Prod | Default | Purpose |
|---|---|---|---|
| `GEMINI_API_KEY` | Optional if BYOK-only; required for shared access code | `""` | Google AI Studio key for Gemma 4 calls |
| `GEMMA_MODEL` | No | `gemma-4-26b-a4b-it` | Strictly `gemma-4-26b-a4b-it` or `gemma-4-31b-it` |
| `ACCESS_CODE` | Required if shared code mode enabled | `""` | Shared visitor access code (takes precedence over `ACCESS_PASSWORD`) |
| `ACCESS_PASSWORD` | Legacy alias only | `""` | Fallback alias for `ACCESS_CODE` |
| `FRONTEND_ORIGIN` | Yes | `http://localhost:3000` | Exact comma-separated HTTPS frontend origins (no wildcards) |
| `ALLOW_LOCAL` | No | `false` | **Must remain `false` in production** to block localhost/loopback SSRF |
| `PORT` | Host-managed | `8000` | Bind port for Uvicorn |
| `TMPDIR` | No | `/tmp` | Parent dir for ephemeral temp PNGs (Phase 3/7) |
| `TRUST_PROXY_HEADERS` | No | `false` | Set `true` only behind a trusted reverse proxy (enforced starting in Phase 3) |

---

## Health-Check Expectations

- **Liveness check path:** `GET /health`
- **Expected HTTP status:** `200 OK`
- **Current Phase 1 response:** `status: "ok"`, `browser_ready: false`, `screenshot_ok: null`, `gemma_model`, `gemma_configured`, `code_enabled`, `allow_local`, `busy: false`.
- **Target Phase 4+ deep check:** `GET /health?probe=true` returning `browser_ready: true` and `screenshot_ok: true`.

---

## Prerequisites & Security Reminders

1. Serve both frontend and backend strictly over **HTTPS**.
2. Keep `ALLOW_LOCAL=false` in production.
3. Set `FRONTEND_ORIGIN` to the exact production frontend URL (no trailing slash, no `*`).
4. Keep secrets exclusively in host secret stores; verify `.dockerignore` excludes `.env*` and local virtual environments.
5. Do not scale backend replicas above `1` while state remains in-process RAM (`MemoryStore`).
6. Confirm container RAM allocation after Phase 4 Playwright integration (exact RAM ceiling has not been benchmarked yet).
7. Always keep the Docker base image tag synchronized with `playwright==...` in `backend/requirements.txt`.
