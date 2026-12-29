# API Specification — UIAutopsy

Complete reference for **all 11 existing FastAPI endpoints** verified directly from `backend/app/main.py` and `backend/app/models.py`. No endpoints are invented.

## Table of Contents
1. [Global Conventions & Auth](#1-global-conventions--auth)
2. [Error Envelope & Status Codes](#2-error-envelope--status-codes)
3. [Endpoint Summary](#3-endpoint-summary)
4. [Detailed Endpoint Reference](#4-detailed-endpoint-reference)
5. [Related Documents](#5-related-documents)

---

## 1. Global Conventions & Auth

- **Base URL:** Configured via `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).
- **Auth Headers (required on all endpoints except `GET /health`):**
  - `X-User-Gemma-Key: <visitor_key>` (takes precedence if present; length `>= 10`, no whitespace; HTTPS enforced client-side off localhost).
  - `X-Access-Code: <code_value>` (or legacy alias `X-Access-Password: <code_value>`) matched against `ACCESS_CODE` or `ACCESS_PASSWORD`.
- **Rate Limits (per `request.client.host`, 60-second sliding window):**
  - Write limiter (`POST` routes): `RATE_LIMIT_REQUESTS = 30` req / 60 s.
  - Read limiter (`GET /scans/{id}`, `/audits/{id}`, `/audits/{id}/images/{name}`): `max(rate * 8, 240) = 240` req / 60 s.
  - Note: `GET /health` has no auth and no rate limit.
- **CORS:** `allow_origins` parsed from comma-separated `FRONTEND_ORIGIN` (trailing slashes stripped), `allow_credentials=False`.

---

## 2. Error Envelope & Status Codes

All errors return JSON:
```json
{
  "error": {
    "code": "design_mismatch",
    "message": "The uploaded design screenshot does not match this URL (...)."
  }
}
```

Common codes: `bad_input` (400), `bad_url` (400), `scan_not_found` (400/404), `unreachable` (400), `invalid_key` (401), `wrong_code` (401), `unauthorized` (401), `owner_mismatch` (403), `forbidden` (403), `not_found` (404), `file_too_large` (413), `design_mismatch` (422), `invalid_data` (422), `rate_limited` (429), `quota_finished` (429), `busy` (503), `timeout` (503), `model_unavailable` (503), `server_misconfigured` (503).

---

## 3. Endpoint Summary

| Method | Path | Auth | Limiter | Purpose |
|---|---|---|---|---|
| `GET` | `/health` | None | None | Liveness, config & optional Chromium screenshot probe |
| `POST` | `/scan` | Required | Write | Synchronous page scan + Gemma 4 planning + mismatch check |
| `POST` | `/scans` | Required | Write | Async polled page scan (used by frontend) |
| `GET` | `/scans/{scan_id}` | Required + Owner | Read | Poll async scan job progress/result |
| `POST` | `/audits` | Required + Owner | Write | Start background audit (1 active slot) |
| `POST` | `/audits/{audit_id}/cancel` | Required + Owner | Write | Cancel active audit and keep partial results |
| `GET` | `/audits/{audit_id}` | Required + Owner | Read | Poll audit progress and results |
| `POST` | `/audits/{audit_id}/retest` | Required + Owner | Write | Re-audit 1 control with optional overrides (90 s timeout) |
| `GET` | `/audits/{run_id}/images/{name}` | Required + Owner | Read | Fetch protected scan/audit PNG or JPEG |
| `POST` | `/fixes` | Required (+ Owner if `audit_id`) | Write | Generate AI fix plan (`single`, `all_broken`, `general`) |
| `POST` | `/chat` | Required (+ Owner if `audit_id`/`scan_id`) | Write | Contextual Gemma 4 chat with optional images/code |

---

## 4. Detailed Endpoint Reference

### 4.1 `GET /health` *(Implemented — Phase 4)*
- **Query:** `probe: bool = false` (if `true`, renders local HTML inside a fresh isolated Chromium context and captures a PNG screenshot — no external navigation).
- **200 Response:**
```json
{
  "status": "ok",
  "browser_ready": true,
  "screenshot_ok": null,
  "gemma_model": "gemma-4-26b-a4b-it",
  "gemma_configured": true,
  "code_enabled": true,
  "allow_local": false,
  "busy": false
}
```
- **Probe Errors (`?probe=true`):** `503 browser_unavailable` (Chromium not ready), `503 browser_probe_failed` (screenshot capture failed or returned empty bytes).
- **Current Mounted Status (Through Phase 12):** All **`11`** documented routes are mounted — `GET /health`, `POST /scan`, `POST /scans`, `GET /scans/{scan_id}`, `POST /audits`, `GET /audits/{audit_id}`, `POST /audits/{audit_id}/cancel`, `POST /audits/{audit_id}/retest`, `GET /audits/{run_id}/images/{name}`, `POST /fixes`, and `POST /chat`. Optional `X-Gemma-Model` header is validated strictly against `ALLOWED_GEMMA_MODELS` (`422` otherwise).
- **Phase 0 Decision #3:** `scan_not_found` is standardized on HTTP `404` across `GET /scans/{scan_id}`, `POST /audits`, and `POST /audits/{audit_id}/retest`.
- **Phase 6+7 Additions:** `AuditCreateRequest` and `ControlRetestRequest` accept `analyze_with_ai: bool = true`. `AuditTotals` adds `not_found`. `AuditResult` separates `deterministic_verdict` (`DeterministicVerdict`) and `ai_assessment` (`AIAssessment | null`) plus `needs_review`, `interaction_type`, `initial_url`, `final_url`, and `duration_ms`. `Audit` adds `ai_done`, `ai_total`, and `ai_stage`. `ScanResponse` adds `offset_reset`.

### 4.2 `POST /scan` (Sync) & 4.3 `POST /scans` (Async)
- **Content-Type:** `multipart/form-data`
- **Form Fields:**
  - `url` (required, string, `<= 2048` chars, SSRF-validated).
  - `image` (optional single `UploadFile`) and/or `images` (optional `list[UploadFile]`). Combined count: `1–5` PNG/JPEG files, max `5 MB` each, max `15 MB` total.
  - `requirements` (optional string, default `""`, max `2000` chars).
  - `section` (optional string, default `"full"`, allowed: `"full" | "top" | "middle" | "bottom"`).
  - `batch_offset` (optional int, default `0`, clamped `>= 0`).
- **`POST /scan` 200 Response (`ScanResponse`):**
```json
{
  "scan_id": "0123456789abcdef0123456789abcdef",
  "url": "https://example.com",
  "page_title": "Example",
  "screenshot_image": "abcdef0123456789abcdef0123456789.png",
  "slice_images": [{ "label": "Top", "y_offset": 0, "image": "1111...png" }],
  "viewport_width": 1280,
  "viewport_height": 720,
  "page_height": 1440,
  "section": "full",
  "batch_offset": 0,
  "total_available_controls": 16,
  "has_more_controls": false,
  "controls": [{ "id": 1, "role": "button", "name": "About", "box": {"x":10,"y":10,"w":80,"h":32}, "locator": "...", "disabled": false, "tag": "button", "href": null, "input_type": null }],
  "omitted_controls": 0,
  "plans": [{ "control_id": 1, "purpose": "...", "expected_change": "...", "setup_steps": [], "risky": false }],
  "missing": [],
  "gemma_available": true,
  "warning": null,
  "controls_note": null
}
```
- **`POST /scan` Errors:** `400 bad_url` / `bad_input` / `unreachable`, `401 invalid_key` / `wrong_code`, `413 file_too_large`, `422 design_mismatch` / `invalid_data`, `429 rate_limited`, `503 server_misconfigured`.
- **`POST /scans` 200 Response (`ScanJobStatus`):**
```json
{
  "scan_id": "0123456789abcdef0123456789abcdef",
  "state": "running",
  "progress": 10,
  "stage": "Validated URL and 1 design image(s) — starting browser...",
  "waiting_for_gemma": false,
  "result": null,
  "error": null
}
```
  *(Note: Failures inside the async task set `state="failed"` and `error="..."`, including design mismatch.)*

### 4.4 `GET /scans/{scan_id}`
- **200 Response:** `ScanJobStatus` (`state` in `"queued" | "running" | "done" | "failed"`, `result` populated when `"done"`).
- **Errors:** `401`, `403 owner_mismatch`, `404 not_found`, `429`.

### 4.5 `POST /audits`
- **Content-Type:** `application/json`
- **Body (`AuditCreateRequest`):**
```json
{
  "scan_id": "0123456789abcdef0123456789abcdef",
  "control_ids": [1, 2, 4],
  "expected_overrides": { "2": "Opens the About modal with app info." },
  "purpose_overrides": { "2": "Open app info modal" },
  "setup_steps_overrides": { "6": [{ "kind": "type", "control_id": 5, "text": "design" }] }
}
```
- **200 Response:** `{ "audit_id": "fedcba9876543210fedcba9876543210" }`
- **Errors:** `400 scan_not_found` / `bad_input`, `401`, `403 owner_mismatch`, `422 invalid_data` (unknown control ID), `429`, `503 busy`.

### 4.6 `POST /audits/{audit_id}/cancel`
- **200 Response:** `Audit` with preserved partial `results`, recomputed `totals`, `state="done"`, and `"Cancelled after ..."` message (or unchanged if already `done`/`failed`).
- **Errors:** `401`, `403 owner_mismatch`, `404 not_found`, `429`.

### 4.7 `GET /audits/{audit_id}`
- **200 Response (`Audit`):** `id`, `url`, `state`, `done`, `total`, `message`, `results[]`, `totals`, `missing[]`, `controls[]`, `plans[]`, `error`, `waiting_for_gemma`.
- **Errors:** `401`, `403 owner_mismatch`, `404 not_found`, `429`.

### 4.8 `POST /audits/{audit_id}/retest`
- **Content-Type:** `application/json`
- **Body (`ControlRetestRequest`):**
```json
{
  "control_id": 2,
  "purpose": "Open About modal",
  "expected_change": "Opens a small modal box with TaskBoard info.",
  "setup_steps": []
}
```
- **200 Response:** Updated `Audit` (sorted `results` by `control_id`, recomputed `totals`).
- **Errors:** `401`, `403 owner_mismatch`, `404 not_found` / `scan_not_found`, `422 invalid_data`, `429`, `503 busy` / `timeout` (90 s).

### 4.9 `GET /audits/{run_id}/images/{name}`
- **200 Response:** Raw `image/png` or `image/jpeg` with header `Cache-Control: private, max-age=3600`.
- **Errors:** `401`, `403 owner_mismatch` (if `run_id` exists under another owner), `404 not_found` (invalid name/path traversal/expired), `429`.

### 4.10 `POST /fixes`
- **Content-Type:** `multipart/form-data`
- **Form Fields:** `mode` (`"single" | "all_broken" | "general"`), `audit_id` (optional), `control_ids` (JSON integer array string, default `"[]"`), `note` (max `2000` chars), `images` (max `2`, `5 MB` each), `code_files` (max `3`, `100 KB` each, allowed extensions).
- **200 Response (`FixResponse`):**
```json
{
  "likely_cause": "...",
  "suggested_change": "...",
  "copy_prompt": "...",
  "grouped_issues": [{ "group_title": "...", "control_ids": [1], "summary": "..." }],
  "cause_is_guess": true,
  "model": "gemma-4-26b-a4b-it"
}
```
- **Errors:** `400 bad_input`, `401`, `403 owner_mismatch`, `404 not_found`, `413 file_too_large`, `422 invalid_data`, `429 rate_limited` / `quota_finished`, `503 model_unavailable`.

### 4.11 `POST /chat`
- **Content-Type:** `multipart/form-data`
- **Form Fields:** `message` (required, `<= 2000` chars), `history` (JSON array of `{"role": "user"|"assistant", "text": "..."}` objects; non-dict items return `422`), `audit_id` (optional), `scan_id` (optional), `selected_control_id` (optional int string), `images` (max `2`, `5 MB` each), `code_files` (max `3`, `100 KB` each).
- **200 Response (`ChatResponse`):**
```json
{
  "reply": "...",
  "model": "gemma-4-26b-a4b-it",
  "used_context": true
}
```
- **Errors:** `400 bad_input`, `401`, `403 owner_mismatch`, `413 file_too_large`, `422 invalid_data`, `429`, `503 model_unavailable`.

---

## 5. Related Documents

- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md)
- [ERROR_HANDLING.md](./ERROR_HANDLING.md)
- [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md)
- [diagrams/frontend-backend-communication.md](./diagrams/frontend-backend-communication.md)
