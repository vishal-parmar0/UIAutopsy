# Diagram 08 — Data Flow & Ephemeral Storage

Tracks where every piece of user data travels, how long it persists, and where secrets/PII are redacted or withheld.

```mermaid
flowchart LR
    subgraph Client["Browser Client"]
        INPUT["Target URL, 1-5 Design Images, Requirements, Notes, Optional Code Files"]
        CRED["Access Code or BYOK Gemma Key (React RAM only)"]
        THEME["uiautopsy_theme_v1 (localStorage)"]
        HIST["uiautopsy_history_v1 (max 15 snapshots, 1h TTL, no credentials)"]
        BLOBS["AuthImage blob URL cache (max 160 in RAM)"]
    end

    subgraph Server["FastAPI Process (backend/app/)"]
        SCANS["_scans dict (ScanRecord, 1h TTL)"]
        JOBS["_scan_jobs dict (ScanJobStatus, 1h TTL)"]
        AUDITS["_audits dict (AuditRecord, 1h TTL)"]
        DISK["$TMPDIR/uiautopsy/run_id/*.png (1h TTL, deleted on mismatch/expiry)"]
        REDACT["state.py secret/JWT redaction before diffing localStorage"]
    end

    subgraph External["External APIs"]
        TARGET["Target App DOM / Network"]
        GEMMA["Google GenAI (Gemma 4, JPEG max 768px w, q=72)"]
    end

    INPUT -->|"Multipart upload"| Server
    CRED -->|"Request headers only"| Server
    Server -->|"Navigate & capture"| TARGET
    TARGET -->|"DOM state + screenshots"| REDACT
    REDACT -->|"Bounded JSON + resized JPEG"| GEMMA
    Server --> SCANS
    Server --> JOBS
    Server --> AUDITS
    Server --> DISK
    DISK -->|"Protected GET /audits/id/images/name"| BLOBS
    AUDITS -->|"Completed snapshot"| HIST
```
