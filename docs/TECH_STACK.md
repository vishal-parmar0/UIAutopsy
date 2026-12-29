# Technology Stack — UIAutopsy

All versions below are verified directly from `frontend/package.json`, `backend/requirements.txt`, `backend/Dockerfile`, and `.github/workflows/ci.yml`.

## Table of Contents
1. [Frontend Technologies](#1-frontend-technologies)
2. [Backend Technologies](#2-backend-technologies)
3. [Browser Automation & Container Runtime](#3-browser-automation--container-runtime)
4. [AI SDK & Allowed Models](#4-ai-sdk--allowed-models)
5. [CI & Development Tooling](#5-ci--development-tooling)
6. [Compatibility & Engineering Notes](#6-compatibility--engineering-notes)
7. [Related Documents](#7-related-documents)

---

## 1. Frontend Technologies

| Technology | Pinned Version | Purpose | Why Used |
|---|---|---|---|
| **Next.js** | `16.5.3` | App Router framework, routing (`/`, `/sample`, `/audit`), build pipeline | File-based routing, zero-config TS + CSS Modules, static/SSR flexibility |
| **React** | `19.3.1` | Component rendering & hooks state | Required by Next.js 16 and React Flow |
| **React DOM** | `19.3.1` | Browser DOM renderer | Paired with React `19.3.1` |
| **TypeScript** | `5.9.3` | Static typing (`npm run lint` runs `tsc --noEmit`) | Enforces API contract alignment via `frontend/lib/types.ts` |
| **@xyflow/react** | `13.1.0` | Interactive node-based canvas on `/audit` | Pan/zoom, minimap, draggable control cards, viewport fitting |
| **CSS Modules** | Built-in (Next.js) | Scoped styles (`landing`, `sample`, `workspace`) | Zero runtime CSS-in-JS overhead; clean CSS custom property theming |
| **@types/node** | `26.6.12` | Dev TypeScript types | Type-checking build/env references |
| **@types/react / react-dom** | `19.3.4` / `19.3.0` | Dev TypeScript types | Type-checking React 19 components |

- **No UI component libraries** (no Tailwind, MUI, Radix, shadcn, or icon packs — icons are custom inline SVGs in `frontend/components/Icons.tsx`).
- **Node version in CI:** `22` (`.github/workflows/ci.yml`).
- **Next config:** `frontend/next.config.ts` is minimal/empty (`{}`).

## 2. Backend Technologies

| Technology | Pinned Version | Purpose | Why Used |
|---|---|---|---|
| **Python** | `3.12` (CI) / Docker noble base (`python3`) | Runtime language | Strong async ecosystem and first-class Playwright + GenAI SDK support |
| **FastAPI** | `0.169.0` | REST API framework, OpenAPI, dependency injection | Async native, Pydantic v2 validation, clean DI for testing |
| **Uvicorn (`standard`)** | `0.58.0` | ASGI server (`--workers 1`) | Runs FastAPI async event loop with low memory footprint |
| **Pydantic** | `2.14.4` | Request/response/domain schema validation | Strict typing and JSON serialization across `models.py` |
| **Pillow** | `13.0.0` | Image upload validation, `#id` bounding-box overlays, JPEG resizing | Prevents corrupt uploads and shrinks PNGs to `<= 768px` JPEG before AI calls |
| **python-multipart** | `0.0.37` | Multipart form-data file upload parsing | Required by FastAPI for `/scan`, `/scans`, `/fixes`, `/chat` |
| **python-dotenv** | `1.2.5` | Local `.env` loading | Developer convenience; optional in container hosting |
| **httpx** | `0.29.0` | Test HTTP client dependency (FastAPI `TestClient`) | Used by backend test suite |
| **pytest** | `9.2.0` | Test runner | Runs 14 backend test modules (`82` tests) |
| **pytest-asyncio** | `1.5.0` | Async test execution | Supports testing `BrowserManager` and `GemmaClient` coroutines |

## 3. Browser Automation & Container Runtime

| Technology | Pinned Version | Purpose |
|---|---|---|
| **Playwright (Python)** | `1.66.1` | Headless Chromium launching, isolated `BrowserContext`, DOM evaluation, route interception, screenshots |
| **Docker base image** | `mcr.microsoft.com/playwright/python:v1.66.1-noble` | Pre-installed Chromium + OS shared libraries matching `playwright==1.66.1` |

> [!IMPORTANT]
> Always keep the Docker image tag version (`v1.66.1-noble`) synchronized with `playwright==1.66.1` in `backend/requirements.txt` to avoid missing browser executable errors.

## 4. AI SDK & Allowed Models

| Technology / Model | Version / Identifier | Purpose |
|---|---|---|
| **google-genai** | `3.12.0` | Official Google GenAI Python SDK (`genai.Client`, `types.GenerateContentConfig`, `ThinkingConfig`) |
| **gemma-4-26b-a4b-it** | Default (`DEFAULT_GEMMA_MODEL`) | Primary Gemma 4 multimodal model for scan planning, judgement, fix plans, and chat |
| **gemma-4-31b-it** | Secondary / failover | Alternate Gemma 4 multimodal model; automatic failover on `503`/`504` |

- **Strict enforcement:** Both `Settings.__post_init__()` (`config.py`) and `GemmaClient.__init__()` (`client.py`) raise `ValueError` if any model outside `ALLOWED_GEMMA_MODELS` is configured (tested in `test_security.py` and `test_gemma_client.py`).

## 5. CI & Development Tooling

- **GitHub Actions (`.github/workflows/ci.yml`):**
  - `backend` job (`ubuntu-latest`, Python `3.12`): installs `requirements.txt`, runs `python -m playwright install --with-deps chromium`, executes `PYTHONPATH=. pytest -v`.
  - `frontend` job (`ubuntu-latest`, Node `22`): runs `npm ci`, `npm run lint` (`tsc --noEmit`), and `npm run build`.
- **Linting caveat:** `npm run lint` runs `tsc --noEmit` only; ESLint/Prettier are **not** configured in `frontend/package.json`.

## 6. Compatibility & Engineering Notes

- **Local Python version check:** CI pins Python `3.12`. Ensure local virtual environments match `3.12` (newer minor versions such as `3.14` are not tested in CI).
- **No ESLint / Ruff / Mypy:** ESLint (frontend) and Ruff/Mypy (backend) are not currently configured.
- **Single-worker constraint:** Because `MemoryStore` is in-process RAM, running Uvicorn with `--workers > 1` breaks shared scan/audit/image lookups and rate limits.

## 7. Related Documents

- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md)
- [DEVELOPMENT_GUIDE.md](./DEVELOPMENT_GUIDE.md)
- [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md)
- [DECISION_LOG.md](./DECISION_LOG.md)
