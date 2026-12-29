# Error Handling & Recovery — UIAutopsy

Verified from `backend/app/main.py`, `backend/app/gemma/client.py`, `backend/app/browser/run.py`, `frontend/lib/api.ts`, and `frontend/app/audit/page.tsx`.

## Table of Contents
1. [Backend Error Envelope & HTTP Mapping](#1-backend-error-envelope--http-mapping)
2. [API & Validation Failures](#2-api--validation-failures)
3. [Browser Automation Failures](#3-browser-automation-failures)
4. [Gemma 4 AI Service Failures](#4-gemma-4-ai-service-failures)
5. [Timeouts Reference](#5-timeouts-reference)
6. [Frontend Handling & Recovery UX](#6-frontend-handling--recovery-ux)
7. [Related Documents](#7-related-documents)

---

## 1. Backend Error Envelope & HTTP Mapping

FastAPI exception handlers in `backend/app/main.py` normalize every `HTTPException` and `RequestValidationError` to:
```json
{ "error": { "code": "<machine_code>", "message": "<human-readable message>" } }
```

Default status-to-code mapping: `400 -> bad_input`, `401 -> unauthorized`, `403 -> forbidden`, `404 -> not_found`, `413 -> file_too_large`, `422 -> invalid_data`, `429 -> rate_limited`, `503 -> service_unavailable`. Endpoints override `code` with specific values via tuple details (`("design_mismatch", "...")`, `("owner_mismatch", "...")`, etc.).

---

## 2. API & Validation Failures

| Error Code | HTTP | Trigger | Recovery |
|---|---|---|---|
| `bad_url` | `400` | Invalid scheme, creds, metadata/private/loopback IP, unresolvable DNS | Fix URL or enable `ALLOW_LOCAL=true` locally |
| `bad_input` | `400` | Missing images, empty controls selection, empty chat message, expired `scan_id` on `/audits` | Supply required input or re-scan |
| `unreachable` | `400` | Target page failed to load in Chromium (`/scan`) | Verify target URL is live and reachable |
| `wrong_code` | `401` | Missing or incorrect access code | Re-open `AccessModal` on code tab or switch to BYOK |
| `invalid_key` | `401` | Malformed BYOK key (`<10` chars/whitespace) or Google rejected key | Re-enter valid key (never falls back to host key) |
| `owner_mismatch` | `403` | Resource belongs to a different access code or BYOK key | Start a new scan/audit under current credentials |
| `not_found` / `scan_not_found` | `404` | Expired (> 1 h), missing, invalid filename, or server restarted | Re-scan/re-run audit |
| `file_too_large` | `413` | Image > `5 MB`, combined designs > `15 MB`, code file > `100 KB` | Compress/reduce files |
| `design_mismatch` | `422` | Uploaded screenshot does not match target URL (`high`/`medium` confidence) | Upload matching screenshot or correct URL; temp files deleted |
| `invalid_data` | `422` | Bad section, bad `control_ids`, unsupported code extension, non-dict chat `history`, > max chars | Fix payload |
| `rate_limited` | `429` | > `30` writes/60s or > `240` reads/60s per IP | Wait up to 60 s |
| `quota_finished` | `429` | Gemma 4 API quota exhausted | Try later or switch to BYOK key |
| `busy` | `503` | Active audit/re-audit slot already held | Wait or cancel active audit; link to `/sample` |
| `server_misconfigured` | `503` | Access code submitted when server has no `ACCESS_CODE`/`ACCESS_PASSWORD` | Configure server or use BYOK key |
| `model_unavailable` | `503` | Missing key or both Gemma 4 models overloaded/timed out | Retry shortly |
| `timeout` | `503` | Re-audit exceeded `90 s` | Retry single control |

---

## 3. Browser Automation Failures

Instead of crashing the entire audit, `BrowserManager.test_control_once()` captures per-control errors inside `ControlRunEvidence.unclear_reason`, turning them into `status="unclear"`, `decided_by="code"`, `tries=1`:
- External link or non-web (`mailto:`, `tel:`) scheme → skipped safely without navigating.
- Disabled control → skipped cleanly.
- Intercepted pointer events (modal/cookie overlay blocking control) → descriptive message.
- Locator missing after setup steps / action timeout → descriptive message.
- Sub-request blocked by SSRF `route()` guard → `blocked_request=True`.
- Unexpected Playwright error → `evidence.error` (truncated to 200 chars) + `unclear_reason` (140 chars).

If an audit loop throws an unexpected exception, `_run_audit_task()` logs it server-side, marks `state="failed"`, hides stack traces (`"Audit failed: {type(exc).__name__}"`), and releases the audit slot in `finally`.

---

## 4. Gemma 4 AI Service Failures

- **Transient `429`/`503`/`504`/timeout/reset:** Automatic retry with backoff; `waiting_for_gemma=True` surfaced to UI.
- **Persistent `503`/`504` overload:** Automatic failover `gemma-4-26b-a4b-it` ↔ `gemma-4-31b-it`.
- **Both models fail during Scan (`understand()`):** Falls back to `build_fallback_plan()` + warning (except `DesignMismatchError` and `GemmaInvalidKeyError`, which abort cleanly).
- **Both models fail during Audit (`judge()`):** Falls back to `evaluate_code_evidence_match()` (`decided_by="code"`) on changed screens, or `code` `works` when `expects_no_change()` is true on empty diffs; unresolved cases return `unclear` with explanation reminding the user to re-audit once Gemma 4 recovers.
- **Malformed JSON reply:** 1 repair prompt retry (`build_repair_prompt()`). Second failure: fallback plans (`understand`), `unsure` (`judge`), or `503 model_unavailable` (`suggest_fix`).
- **Invalid key (`401`/`403`):** Stops immediately — **no failover** and **no host-key fallback**.

---

## 5. Timeouts Reference

| Operation | Timeout | Source |
|---|---|---|
| Target `page.goto()` | `25 s` | `browser/run.py` |
| Initial load settle / setup settle / click settle | `2.5 s` / `2.0 s` / `5.0 s` | `browser/run.py`, `config.py` |
| Locate / scroll / click / fill | `4–5 s` | `browser/run.py` |
| Gemma 4 single request | `20 s` (`REQUEST_TIMEOUT_MS`) | `gemma/client.py` |
| Audit cancel task wait | `2.5 s` | `main.py` |
| Single-control re-audit (`/retest`) | `90 s` | `main.py` |
| Full audit (`/audits`) | `480 s` (`8 min`) | `config.py`, `main.py` |
| Frontend slow-wake notice (`/health`) | `2.5 s` | `audit/page.tsx` |

---

## 6. Frontend Handling & Recovery UX

- **`ApiError` & `shouldShowSampleLink()` (`frontend/lib/api.ts`):** Automatically displays a **View sample report →** link on `401`, `429`, `503`, `wrong_code`, `invalid_key`, `limit_reached`, `busy`, `quota_finished`, or `rate_limited`.
- **Auth errors (`401`):** Automatically reopen `AccessModal` on the appropriate tab (`user_key` vs `code`) preserving the server error message.
- **Client-side BYOK guard:** Throws `ApiError(400, "insecure_transport", ...)` before sending the key over non-HTTPS off localhost.
- **Chat errors:** Render inline inside the chat thread with a **Resend message** button.
- **`AuthImage` errors:** Fall back cleanly to `"No preview"` or `"Enter access code or key to load preview"`.

---

## 7. Related Documents

- [API_SPECIFICATION.md](./API_SPECIFICATION.md)
- [AI_INTEGRATION.md](./AI_INTEGRATION.md)
- [BROWSER_AUTOMATION.md](./BROWSER_AUTOMATION.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
