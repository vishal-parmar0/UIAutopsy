# Diagram 02 — Frontend / Backend Communication

Sequence of all HTTP calls made by `frontend/lib/api.ts` against `backend/app/main.py` during a typical end-to-end audit session. The `/sample` route makes zero backend calls.

```mermaid
sequenceDiagram
    participant U as User Browser (/audit)
    participant API as FastAPI Backend
    participant MEM as MemoryStore
    participant BR as Playwright Chromium
    participant G4 as Gemma 4 API

    U->>API: GET /health (no auth)
    API-->>U: 200 status, browser_ready, gemma_configured, code_enabled, allow_local, busy

    U->>API: POST /scans (multipart url, images, requirements, section, batch_offset + auth header)
    API-->>U: 200 ScanJobStatus (state=running, progress=10)

    loop Poll every 600ms (initial 350ms delay)
        U->>API: GET /scans/{scan_id} (auth header)
        API-->>U: 200 ScanJobStatus (progress, stage, waiting_for_gemma, result or error)
    end

    API->>BR: Navigate, capture slices, collect max 30 controls
    API->>G4: understand() with design images + page slices + controls
    G4-->>API: Match check + plans + missing items
    API->>MEM: Save ScanRecord + outlined PNGs (or delete files on DesignMismatchError)

    U->>API: GET /audits/{scan_id}/images/{name} (auth header)
    API-->>U: 200 image/png blob (Cache-Control private max-age=3600)

    U->>API: POST /audits (JSON scan_id, control_ids, overrides + auth header)
    API-->>U: 200 audit_id

    loop Poll every 1500ms while state is queued or running
        U->>API: GET /audits/{audit_id} (auth header)
        API-->>U: 200 Audit (done, total, results, totals, waiting_for_gemma)
    end

    opt User clicks Cancel
        U->>API: POST /audits/{audit_id}/cancel (auth header)
        API-->>U: 200 Audit (partial results, state=done)
    end

    opt User edits expected behavior or setup steps and clicks Re-audit
        U->>API: POST /audits/{audit_id}/retest (JSON control_id, overrides + auth header)
        API-->>U: 200 Updated Audit
    end

    opt User asks for Fix plan
        U->>API: POST /fixes (multipart mode, audit_id, control_ids, note, images, code_files)
        API-->>U: 200 FixResponse
    end

    opt User sends Chat message
        U->>API: POST /chat (multipart message, history, audit_id/scan_id, selected_control_id, files)
        API-->>U: 200 ChatResponse
    end
```
