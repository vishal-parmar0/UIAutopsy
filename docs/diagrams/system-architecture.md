# Diagram 01 — High-Level System Architecture

This diagram reflects the **current implemented architecture** of UIAutopsy (`backend/`, `frontend/`, and standalone `demo/`). There is no database server or message queue; all state is ephemeral inside one FastAPI worker process and temporary disk storage.

```mermaid
flowchart TB
    subgraph User["User Browser"]
        UI["Next.js 16 Frontend (React 19, TypeScript, React Flow)"]
        LS["localStorage (uiautopsy_theme_v1, uiautopsy_history_v1)"]
        RAM["React RAM State (Access Code or BYOK Gemma Key)"]
        UI <--> LS
        UI <--> RAM
    end

    subgraph Hosting["Backend Service (FastAPI, Uvicorn --workers 1)"]
        API["FastAPI App (backend/app/main.py)"]
        SEC["Security Guard (security.py: SSRF, HMAC, RateLimiter)"]
        STORE["MemoryStore (store.py: In-memory dicts + 1h TTL)"]
        TMP["Temp Disk ($TMPDIR/uiautopsy/run_id)"]
        JUDGE["Judge Rules & Verdict (judge/rules.py, verdict.py)"]
        BM["BrowserManager (browser/run.py: 1 Chromium process)"]
        GC["GemmaClient (gemma/client.py: Gemma 4 only)"]

        API --> SEC
        API --> STORE
        STORE --> TMP
        API --> JUDGE
        API --> BM
        API --> GC
    end

    subgraph External["External Targets & Services"]
        TARGET["Target Web Application (HTTP/HTTPS)"]
        GENAI["Google GenAI API (gemma-4-26b-a4b-it / gemma-4-31b-it)"]
        DEMO["Standalone TaskBoard Demo (demo/ on separate static server)"]
    end

    UI -->|"REST + Multipart + Auth Headers"| API
    BM -->|"Isolated BrowserContext per action"| TARGET
    BM -.->|"Only when ALLOW_LOCAL=true locally"| DEMO
    GC -->|"HTTPS via google-genai SDK"| GENAI
```
