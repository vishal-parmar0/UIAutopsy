# Database Design & Storage Architecture — UIAutopsy

> [!IMPORTANT]
> **There is NO database in the current UIAutopsy implementation.** No SQL, NoSQL, SQLite, Redis, or object storage service exists. All server state lives in process RAM (`MemoryStore`) plus temporary disk files with a 1-hour TTL. Section 4 outlines a **proposed future schema** strictly separated from current behavior.

## Table of Contents
1. [Current Persistence Approach](#1-current-persistence-approach)
2. [In-Memory & File Entities](#2-in-memory--file-entities)
3. [Browser Storage & Storage Lifecycle](#3-browser-storage--storage-lifecycle)
4. [Proposed Future Database Design (Not Implemented)](#4-proposed-future-database-design-not-implemented)
5. [Related Documents](#5-related-documents)

---

## 1. Current Persistence Approach

| Layer | Mechanism | Path / Key | Retention / TTL | Notes |
|---|---|---|---|---|
| Backend runtime state | Python dicts protected by `threading.Lock` | `backend/app/store.py` (`MemoryStore`) | `3,600 s` (`RUN_TTL_SECONDS`) | Lost immediately on process restart or redeploy |
| Backend screenshots | Temporary files on local disk | `$TMPDIR/uiautopsy/<hex_run_id>/<32hex>.png` | `3,600 s` (pruned lazily on store calls) | Deleted immediately on `DesignMismatchError` |
| Owner HMAC secret | Process-random 32 bytes | `MemoryStore.owner_secret` | Process lifetime | Invalidates old `owner_hash` on restart |
| Active audit mutex | Single string slot + `threading.Lock` | `MemoryStore._active_audit_id` | Duration of 1 audit/re-audit | Enforces concurrency = 1 |
| Frontend history | Browser `localStorage` | `uiautopsy_history_v1` | `1 hour` (max `15` snapshots) | Metadata/results only; zero credentials |
| Frontend theme | Browser `localStorage` | `uiautopsy_theme_v1` | Persistent | `"dark"` or `"light"` |
| Frontend auth | React RAM state (`useState`) | `frontend/app/audit/page.tsx` | Tab lifetime | Never persisted anywhere |
| AuthImage blob cache | Module-level JS `Map` | `frontend/components/AuthImage.tsx` | Tab lifetime (capped at `160` entries) | Revokes oldest object URL on eviction |
| Offline sample report | Static bundled JSON + PNGs | `frontend/lib/sampleReport.json`, `frontend/public/sample/` | Static | Read-only demo data |

---

## 2. In-Memory & File Entities

Verified from `backend/app/store.py` and `backend/app/models.py`:

### `MemoryStore` Dictionaries
- `_scans: dict[str, ScanRecord]` — keyed by 32-char hex `scan_id` (`secrets.token_hex(16)`).
- `_scan_jobs: dict[str, tuple[ScanJobStatus, str, float]]` — `(status, owner_hash, created_at)` keyed by `scan_id`.
- `_audits: dict[str, AuditRecord]` — keyed by 32-char hex `audit_id`.

### Entity Relationships (Current)

```mermaid
erDiagram
    SCAN_RECORD ||--o{ CONTROL : contains
    SCAN_RECORD ||--o{ PLAN : contains
    SCAN_RECORD ||--o{ AUDIT_RECORD : spawns
    SCAN_RECORD ||--|| SCAN_JOB_STATUS : tracked_by
    AUDIT_RECORD ||--o{ RESULT : collects
    AUDIT_RECORD ||--|| AUDIT_TOTALS : summarizes
    PLAN ||--o{ STEP : includes

    SCAN_RECORD {
        string scan_id PK
        string url
        string page_title
        string screenshot_image
        string owner_hash
        string section
        int batch_offset
        float created_at
    }
    SCAN_JOB_STATUS {
        string scan_id PK
        string state
        int progress
        string stage
        bool waiting_for_gemma
        string error
    }
    CONTROL {
        int id
        string role
        string name
        string locator
        bool disabled
        string tag
        string href
        string input_type
    }
    PLAN {
        int control_id
        string purpose
        string expected_change
        bool risky
    }
    STEP {
        string kind
        int control_id
        string text
    }
    AUDIT_RECORD {
        string audit_id PK
        string scan_id FK
        string owner_hash
        float created_at
        string state
        int done
        int total
    }
    RESULT {
        int control_id
        string status
        string decided_by
        string reason
        string before_image
        string after_image
        int tries
    }
```

### Core `ScanRecord` & `AuditRecord` Fields
- **`ScanRecord`:** `scan_id`, `url`, `page_title`, `screenshot_bytes`, `screenshot_image`, `design_image_bytes`, `design_images_bytes` (list), `slice_images` (list of dicts), `requirements`, `viewport_width`, `viewport_height`, `section`, `batch_offset`, `controls`, `omitted_controls`, `plans`, `missing`, `gemma_available`, `warning`, `controls_note`, `owner_hash`, `created_at`.
- **`AuditRecord`:** `audit` (`Audit` model containing `id`, `url`, `state`, `done`, `total`, `message`, `results`, `totals`, `missing`, `controls`, `plans`, `error`, `waiting_for_gemma`), `scan_id`, `owner_hash`, `created_at`.

### Temp File Naming & Validation
- Directory: `TEMP_DIR / <hex_run_id>` (path traversal guarded by verifying `base_dir.resolve() in path.parents`).
- Filenames: `f"{secrets.token_hex(16)}.{ext}"` where `ext` in `{"png", "jpg", "jpeg", "webp"}`.
- Lookup validation: `SAFE_IMAGE_NAME_RE = r"^[a-f0-9]{16,64}\.(png|jpg|jpeg|webp)$"`.

---

## 3. Browser Storage & Storage Lifecycle

- **Creation:** `POST /scans` writes `_scan_jobs`; completion writes `_scans` + PNGs; `POST /audits` writes `_audits` and saves before/after PNGs under `$TMPDIR/uiautopsy/<audit_id>/`.
- **Expiration (`cleanup_expired()`):** Runs lazily inside `save_scan`, `get_scan`, `save_scan_job`, `get_scan_job`, `get_scan_job_with_owner`, `get_audit`, and `get_audit_record` — **no background cron task runs while idle**. Active `_active_audit_id` is exempted from expiry until released.
- **Immediate Deletion:** On `DesignMismatchError`, `store.delete_run_files(scan_id)` removes temp files right away.
- **Notable Memory Behavior:** `ScanRecord` retains raw `screenshot_bytes`, `design_image_bytes`, and `design_images_bytes` (up to `15 MB`) in RAM for up to 1 hour per scan even after PNGs are written to disk.

---

## 4. Proposed Future Database Design (Not Implemented)

> [!NOTE]
> The design below is **PROPOSED for future multi-worker scaling or persistent storage**. It is **not** part of the current product implementation.

If persistence, multi-worker scaling, or team history is added later:
- **PostgreSQL** (metadata & audit records):
  - `workspaces` / `users` (optional auth; maintain BYOK RAM-only option for privacy).
  - `scans` (`id UUID PK`, `url`, `section`, `batch_offset`, `controls JSONB`, `plans JSONB`, `missing JSONB`, `owner_hash`, `expires_at`, `created_at`).
  - `audits` (`id UUID PK`, `scan_id FK`, `state`, `totals JSONB`, `message`, `error`, `owner_hash`, `expires_at`, `created_at`).
  - `audit_results` (`audit_id FK`, `control_id INT`, `status`, `decided_by`, `reason`, `diffs JSONB`, `errors JSONB`, `before_key`, `after_key`, `tries`, PK `(audit_id, control_id)`).
  - `fix_requests` (optional audit log without storing raw API keys).
- **Object Storage (S3 / GCS / R2)** with 1-hour (or configurable) bucket lifecycle rule replacing `$TMPDIR/uiautopsy/` and removing raw bytes from Python RAM.
- **Redis** for distributed rate limiting (`RateLimiter`), scan/audit job queues, and distributed concurrency locks replacing `_active_audit_id`.

---

## 5. Related Documents

- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md)
- [API_SPECIFICATION.md](./API_SPECIFICATION.md)
- [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [diagrams/data-flow.md](./diagrams/data-flow.md)
