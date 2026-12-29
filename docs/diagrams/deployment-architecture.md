# Diagram 09 — Deployment Architecture

Matches `DEPLOY.md`, `backend/Dockerfile`, and `.github/workflows/ci.yml`. Production deployment on Vercel/Render/Railway is documented from repo configuration and remains unverified against live hosted accounts.

```mermaid
flowchart TB
    subgraph CI["GitHub Actions (.github/workflows/ci.yml)"]
        CIB["Backend Job: Python 3.12, pip install, Playwright Chromium, pytest -v"]
        CIF["Frontend Job: Node 22, npm ci, tsc --noEmit, next build"]
    end

    subgraph Prod["Target Production Topology (per DEPLOY.md)"]
        VERCEL["Frontend Host (Vercel or static Node host) - Next.js 16"]
        RENDER["Backend Container (Render / Railway) - Docker Playwright v1.66.1-noble"]
        ENV_B["Backend Env: GEMINI_API_KEY, GEMMA_MODEL, ACCESS_CODE/PASSWORD, FRONTEND_ORIGIN, ALLOW_LOCAL=false, PORT"]
        ENV_F["Frontend Env: NEXT_PUBLIC_API_URL (HTTPS)"]
        GOOGLE["Google GenAI API (Gemma 4 endpoints)"]
        PUBLIC_APP["Public Target Website (HTTPS/HTTP)"]
        USER["Visitor Browser (HTTPS required for BYOK key)"]
    end

    USER -->|"HTTPS"| VERCEL
    USER -->|"HTTPS + Auth Headers"| RENDER
    RENDER --> ENV_B
    VERCEL --> ENV_F
    RENDER -->|"1 Chromium worker"| PUBLIC_APP
    RENDER -->|"HTTPS"| GOOGLE
```
