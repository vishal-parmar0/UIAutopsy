# Deployment Guide — UIAutopsy

> **Status:** Production-preparation guide. **UIAutopsy is not deployed yet.** Do not claim deployment succeeded until live health probes and smoke tests pass on your target host.

---

## Architecture Overview

- **Frontend:** [Vercel](https://vercel.com) (Node.js `22+`, Next.js `16.5.3` static/SSR output with CSP & security headers from `frontend/next.config.ts`).
- **Backend:** Docker container host with enough RAM for headless Chromium (e.g., Render or Railway), built from [`backend/Dockerfile`](backend/Dockerfile).
- **Standalone Demo (`demo/`):** Host separately as a static site if you want a public live demo target.

---

## Frontend Deployment (Vercel)

- **Root directory:** `frontend`
- **Install command:** `npm ci`
- **Build command:** `npm run build`
- **Environment variables:**
  - `NEXT_PUBLIC_API_URL=https://<your-backend-host>` (must be `https://` in production so BYOK transport checks pass).

Never place `GEMINI_API_KEY`, `ACCESS_CODE`, or `ACCESS_PASSWORD` in frontend env vars.

---

## Backend Deployment (Render / Railway via Docker)

- **Dockerfile:** `backend/Dockerfile`
- **Base image:** `mcr.microsoft.com/playwright/python:v1.66.1-noble` (exact match for `playwright==1.66.1`).
- **Startup command:** `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1`
  - **Single worker (`--workers 1`) and single replica (`1`) are mandatory** because `MemoryStore`, `RateLimiter`, HMAC `owner_secret`, and the concurrency slot live in process RAM.

### Environment Variables

| Variable | Required in Prod | Default | Notes |
|---|---|---|---|
| `GEMINI_API_KEY` | Required for shared code mode | `""` | Google AI Studio key for Gemma 4 only |
| `GEMMA_MODEL` | No | `gemma-4-26b-a4b-it` | Strictly `gemma-4-26b-a4b-it` or `gemma-4-31b-it` |
| `ACCESS_CODE` | Required for shared code mode | `""` | Shared visitor access code (takes precedence over `ACCESS_PASSWORD`) |
| `ACCESS_PASSWORD` | Legacy alias | `""` | Optional fallback alias |
| `FRONTEND_ORIGIN` | Yes | `http://localhost:3000` | Exact comma-separated HTTPS frontend origins (no wildcards `*`) |
| `ALLOW_LOCAL` | Yes | `false` | **Must remain `false` in production** |
| `PORT` | Host-managed | `8000` | Bind port for Uvicorn |
| `TMPDIR` | No | `/tmp` | Parent dir for ephemeral PNGs (1h TTL auto-cleanup) |
| `TRUST_PROXY_HEADERS` | Behind single trusted proxy | `false` | Enables rightmost valid IP extraction for rate limiting & HSTS detection |

---

## Health Checks & Probes

- **Liveness:** `GET /health` → `200 OK` (`status: "ok"`, `browser_ready`, `gemma_model`, `gemma_configured`, `code_enabled`, `allow_local`, `busy`).
- **Deep Chromium Probe:** `GET /health?probe=true` → `200 OK` with `browser_ready: true` and `screenshot_ok: true` (renders local HTML with zero external navigation; returns `503` if Chromium or screenshot capture fails).

---

## Production Security Checklist & Residual Limitations

1. Enforce **HTTPS** on both frontend and backend; verify HSTS is emitted behind your proxy (`TRUST_PROXY_HEADERS=true`).
2. Keep `ALLOW_LOCAL=false` in production.
3. Restrict `FRONTEND_ORIGIN` strictly to your deployed frontend URL(s).
4. Verify `.dockerignore` excludes `.env*`, caches, and local venvs.
5. **Known infrastructure limitations:**
   - DNS rebinding TOCTOU between Python DNS screening and Chromium resolution should be mitigated at the host/VPC egress layer by blocking RFC1918 and cloud metadata IPs (`169.254.169.254`, `100.100.100.200`, `fd00:ec2::254`).
   - Chromium launches with `--no-sandbox` inside standard Docker containers; consider running as non-root with a restricted seccomp profile.
   - `MemoryStore` and `RateLimiter` reset on container restart; do not scale beyond 1 worker/replica without migrating state out-of-process.
   - Docker image build has not been executed in the local development environment (Docker CLI unavailable).
