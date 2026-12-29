# Deployment Architecture — UIAutopsy

Documents the container, hosting configuration, environment variables, and operational constraints verified from `DEPLOY.md`, `backend/Dockerfile`, `backend/.dockerignore`, and `.github/workflows/ci.yml`. See [diagrams/deployment-architecture.md](./diagrams/deployment-architecture.md).

> [!NOTE]
> Live hosted deployments (Vercel, Render, Railway) are **not** verified by repository automation (`UNVERIFIED`). This document reflects the deployment artifacts checked into the repository.

## Table of Contents
1. [Frontend Deployment](#1-frontend-deployment)
2. [Backend Deployment & Browser Runtime](#2-backend-deployment--browser-runtime)
3. [Environment Variable Matrix](#3-environment-variable-matrix)
4. [Production Configuration Checklist](#4-production-configuration-checklist)
5. [Deployment Limitations](#5-deployment-limitations)
6. [Related Documents](#6-related-documents)

---

## 1. Frontend Deployment

- **Target:** Vercel (or any Node 22+ host running `next build` / `next start`).
- **Root directory:** `frontend/`
- **Build command:** `npm run build`
- **Install command:** `npm ci`
- **Required env var:** `NEXT_PUBLIC_API_URL=https://<backend-host>` (baked at build time by Next.js — must be `https://` in production so client-side BYOK transport checks pass).

## 2. Backend Deployment & Browser Runtime

- **Target:** Container host (Render, Railway, Fly.io, etc.) supporting Docker and adequate RAM for headless Chromium.
- **Dockerfile (`backend/Dockerfile`):**
  - Base image: `mcr.microsoft.com/playwright/python:v1.66.1-noble` (exact match to `playwright==1.66.1` in `backend/requirements.txt`).
  - Sets `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1`.
  - Copies `requirements.txt`, installs dependencies (`--no-cache-dir`), copies `app/`.
  - Entry command: `sh -c "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"`.
- **Single-worker requirement:** `--workers 1` is mandatory because `MemoryStore`, `RateLimiter`, and `_active_audit_id` reside in process RAM.
- **Dockerignore (`backend/.dockerignore`):** Excludes `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `.env`, `.env.*`, `tmp`, `tests`, `.DS_Store`.
- **Health check endpoint:** `GET /health` (optional deep check: `GET /health?probe=true`).

## 3. Environment Variable Matrix

| Variable | Service | Required? | Default | Purpose |
|---|---|---|---|---|
| `GEMINI_API_KEY` | Backend | Optional if BYOK-only; required for shared access code | `""` | Server Google AI Studio API key for Gemma 4 |
| `GEMMA_MODEL` | Backend | No | `gemma-4-26b-a4b-it` | Strictly `gemma-4-26b-a4b-it` or `gemma-4-31b-it` |
| `ACCESS_CODE` / `ACCESS_PASSWORD` | Backend | Required if shared code mode enabled | `""` | Shared visitor access code (`ACCESS_CODE` takes precedence) |
| `FRONTEND_ORIGIN` | Backend | Yes (prod) | `http://localhost:3000` | Comma-separated CORS origin allowlist |
| `ALLOW_LOCAL` | Backend | No | `false` | **Must be `false` in production** to block loopback/localhost SSRF |
| `PORT` | Backend | Managed by host | `8000` | Bind port for Uvicorn |
| `TMPDIR` | Backend | No | `/tmp` | Parent dir for `uiautopsy/` temp PNGs |
| `TRUST_PROXY_HEADERS` | `.env.example` only | **Not implemented** | `false` | Listed in `.env.example`, ignored by current `config.py`/`main.py` |
| `NEXT_PUBLIC_API_URL` | Frontend | Yes | `http://localhost:8000` | Public HTTPS backend base URL |

*(Do not place `GEMINI_API_KEY` or `ACCESS_CODE` in frontend env vars.)*

## 4. Production Configuration Checklist

- Set `ALLOW_LOCAL=false`.
- Set `FRONTEND_ORIGIN` to the exact production HTTPS frontend origin (no wildcards).
- Set strong `ACCESS_CODE` / `ACCESS_PASSWORD` (or omit to force BYOK-only mode).
- Serve both frontend and backend strictly over **HTTPS**.
- Verify `GET /health?probe=true` returns `browser_ready: true` and `screenshot_ok: true`.
- Allocate sufficient container RAM (single Chromium + Python + up to 15 MB design uploads per scan in RAM; exact minimum RAM benchmark is `UNVERIFIED`).
- Do **not** deploy `demo/` inside Next.js; host it separately if a public live target is desired.

## 5. Deployment Limitations

- **No horizontal scaling:** Multiple replicas or `--workers > 1` break polling (`GET /scans/{id}`, `GET /audits/{id}`), image fetches, rate limits, and audit slot locking.
- **Cold starts & ephemeral disk:** Container restarts wipe `MemoryStore`, invalidate `owner_secret`, and delete all temp PNGs.
- **Shared proxy IP rate limiting:** Without `TRUST_PROXY_HEADERS` implemented, all visitors behind Render/Railway's reverse proxy share the proxy's `request.client.host` bucket (`30 req/60s` writes).
- **Single concurrent audit:** Visitors receive `503 busy` while another audit or re-audit is executing.
- **External Gemma 4 latency/availability:** Outages (`503`/`504`) are outside host control.

## 6. Related Documents

- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md)
- [DEVELOPMENT_GUIDE.md](./DEVELOPMENT_GUIDE.md)
- [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [diagrams/deployment-architecture.md](./diagrams/deployment-architecture.md)
