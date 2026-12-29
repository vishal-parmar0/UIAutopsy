# Testing Strategy — UIAutopsy

Documents the **14 existing backend pytest modules (`82` passing tests)**, CI validation, and recommended target testing strategy.

## Table of Contents
1. [Existing Verified Test Results](#1-existing-verified-test-results)
2. [Backend Test Suite Inventory (14 Modules)](#2-backend-test-suite-inventory-14-modules)
3. [Frontend Validation & Gaps](#3-frontend-validation--gaps)
4. [Target Test Pyramid (Proposed)](#4-target-test-pyramid-proposed)
5. [Manual Acceptance Test Cases (Broken vs Fixed Controls)](#5-manual-acceptance-test-cases-broken-vs-fixed-controls)
6. [Related Documents](#6-related-documents)

---

## 1. Existing Verified Test Results

### Current Repository Suite (Through Phase 12)
- **`backend/tests/test_health.py`:** `11` tests (health response, Gemma 4 allowlist, env defaults, secret `repr()`).
- **`backend/tests/test_security.py`:** `30` tests (`22` SSRF URL cases + `8` standalone auth/HMAC/redaction/proxy/rate-limit tests).
- **`backend/tests/test_auth_and_api.py`:** `9` tests (headers, CORS, auth/BYOK/HTTPS, fail-closed `403`, `404 scan_not_found`, error envelopes, `TRUST_PROXY_HEADERS` rate limiting, `MemoryStore`, upload validators).
- **`backend/tests/test_security_hardening.py`:** `5` tests (CSP/`Cache-Control: no-store`/conditional HSTS, bounded upload read `413`, unknown-run image `404`/traversal/`X-Gemma-Model` allowlist, TTL disk cleanup, Dockerfile `--workers 1` & Playwright image tag).
- **`backend/tests/test_browser_runtime.py`:** `8` tests (real Chromium lifecycle, startup failure cleanup, `/health` & `/health?probe=true`, probe failures, isolated context cleanup, SSRF loopback/metadata/multi-hop redirect/subresource/scheme blocking, public destination allow check, unreachable/timeout/polling settle/closed page).
- **`backend/tests/test_element_discovery.py`:** `7` tests (`compute_slice_offsets`/pagination unit tests, element types/ARIA roles/names/dedup/visibility, delayed & active polling settle, vertical sections/3 slices/scroll restoration, 30-control batching/offset wrap/empty page, SSRF guard preservation, and `demo/broken` vs `demo/fixed` discovery parity).
- **`backend/tests/test_state_and_judge.py`:** `8` tests (redaction, idle-noise/timestamp/UUID filtering, DOM/URL/theme/list/event diffs, outline rendering, destructive guard, anti-wrong-row delete, deterministic verdict rules, totals & summary).
- **`backend/tests/test_control_testing.py`:** `4` tests (real Chromium control types/safety/SSRF/redirects/cleanup, end-to-end `demo/broken` vs `demo/fixed` TaskBoard API audit & protected image serving, async `/scans`/cancel/retest/ownership/busy slot, exact `11` OpenAPI mounted routes).
- **`backend/tests/test_gemma_and_ai.py`:** `8` tests (mocked Gemma 4 allowlist/key hiding, image compression, BYOK isolation, vision vs text-only fallback, JSON repair retry, `503`/`504` sibling failover vs no failover on `401`/`429`/timeout, disagreement & design mismatch gate, API integration preserving deterministic verdicts on disagreement/AI outage/missing key).
- **`backend/tests/test_fixes_and_chat.py`:** `3` tests (`parse_fix_reply` ID stripping & `cause_is_guess`, `POST /fixes` modes/ownership/validation, `POST /chat` history `422`/ownership/8-turn window/4000-char trim).
- **Total active backend suite:** **`93` tests** across `10` modules (`93 passed`).
- **Frontend unit tests (`npm run test:unit`):** `4` tests (`ReportExport` XSS escaping & URL sanitization, JSON & fix prompt generation, `history` TTL/15-cap pruning, BYOK HTTPS & `X-Gemma-Model` headers).
- **Frontend E2E & visual verification (`frontend/tests/e2e/verify_app.py`):** Verified `/`, `/sample`, and `/audit` across `1440×900`, `1360×768`, `1024×768`, `768×1024`, and `390×844` in both Dark & Light themes, `/sample` offline guarantee (`0` backend calls), and live `/audit` end-to-end flow (scan → audit → `DetailPanel` → mocked `/fixes` & `/chat` → `ExportMenu` → `Escape`).

### Target Reference Suite (Phases 5–10 Backlog)
The 14-module (`82` tests) breakdown below reflects the full target backend test suite once Phases 5–10 are implemented.

---

## 2. Backend Test Suite Inventory (14 Modules)

| Test Module (`backend/tests/`) | Test Count / Focus | What It Verifies |
|---|---|---|
| `test_access_control.py` | 3 tests | Public `/health`, wrong access code `401`, repeated code audits, `busy`/`quota_finished`, BYOK isolation & no host fallback |
| `test_api_and_browser.py` | 3 tests | Auth/validation/path traversal, real Chromium code-only dead button detection, waiting for delayed client-rendered controls |
| `test_cancel_audit.py` | 1 test | Cancelling running audit preserves partial results & releases single audit slot |
| `test_code_evidence_fallback.py` | 7 tests | Gemma 4 `503` failover (`26b` ↔ `31b`), never failing over on invalid key, modal keyword match/reject, targeted delete anti-wrong-row check, theme/nav/textbox/error guards, `_evaluate_single_control` fallback on `503` |
| `test_design_mismatch.py` | 3 tests | `parse_understand_reply` raises on high/medium mismatch only, `understand()` skips repair retry on mismatch, sync `/scan` (`422`) and async `/scans` (`failed`) reject mismatch & skip saving overlay PNGs |
| `test_fixes.py` | 6 tests | `parse_fix_reply` guess enforcement & ID filtering, code-attached non-guess, auth required, `all_broken`, invalid code extension, `503` unavailable |
| `test_full_page_scan.py` | 2 tests | Multi-image design uploads, viewport slices, batch pagination (including out-of-range offset wrap-to-0 regression), multi-image Gemma labeling |
| `test_gemma_client.py` | 4 tests | Rejects Gemini models, retries `429` + repairs bad JSON, `ThinkingLevel.MINIMAL` config, exhausted `503` raises `GemmaUnavailableError` |
| `test_judge_and_parse.py` | 6 tests | Idle clock noise filtering, dark mode & deleted row diffs, identical empty diffs, verdict repeat/disagreement mapping, `parse_understand` ID/step filtering, invalid replies raise |
| `test_live_filter_setup.py` | 3 tests | Live-filter `setup_diffs` forwarded to Gemma, `unclear` when Gemma unavailable, dead search without `setup_diffs` still `broken` |
| `test_no_change_expectation.py` | 4 tests | `expects_no_change()` detection, zero-diff with no-change expectation goes to Gemma (`works`), falls back to code `works` when Gemma down, normal expectation still `broken` |
| `test_scan_and_chat.py` | 3 tests | Async `POST /scans` polling + expected override, `/chat` context & non-dict history errors, `/chat` `503` unavailable |
| `test_security.py` | 8+ parametrized | SSRF unsafe target blocking, `ALLOW_LOCAL` toggling, DNS private IP blocking vs public IP allow, constant-time password compare, safe image filename regex, `RateLimiter`, non-Gemma-4 model rejection |
| `test_setup_steps_override.py` | 1 test | Custom `setup_steps` applied across both `/audits` and `/audits/{id}/retest` |

---

## 3. Frontend Validation & Gaps

- **Present:** `npm run lint` (`tsc --noEmit`), `npm run build` (`next build`).
- **Missing (Gaps):**
  - No ESLint or Prettier config.
  - No unit/component tests (Vitest / React Testing Library) for `DetailPanel`, `BottomInputBar`, `AccessModal`, `ReportExport`, or `AuthImage`.
  - No frontend Playwright E2E suite testing `/`, `/sample`, and `/audit` flows end-to-end against a mocked FastAPI server.
  - Rendered mobile (`390×844`) screenshots remain `UNVERIFIED`.
  - Non-Chromium browser checks (Firefox/Edge/Safari) remain `UNVERIFIED`.

---

## 4. Target Test Pyramid (Proposed)

> [!NOTE]
> Items below beyond the existing 14 backend modules are **PROPOSED** future test coverage.

1. **Unit Tests:** Pure functions (`security.py`, `state.py`, `rules.py`, `verdict.py`, `parse.py`, `ReportExport.ts`, `api.ts`).
2. **Integration Tests:** FastAPI `TestClient` with fake browser/Gemma covering all 11 routes (including concurrency guards on `/scan` & `/scans`, proxy headers, owner isolation, TTL expiry).
3. **Real Browser Tests:** Headless Chromium against `demo/broken/index.html` and `demo/fixed/index.html` (offline local HTML, deterministic, verifying `broken` detection + `works` detection + `setup_steps`).
4. **Frontend Component Tests:** Vitest + Testing Library for `DetailPanel`, `AccessModal`, `BottomInputBar`, and `History` TTL pruning.
5. **E2E Tests:** Playwright driving Next.js UI against a mocked FastAPI backend to verify upload, mismatch error banner, polling, cancel, re-audit, chat, and exports.

---

## 5. Manual Acceptance Test Cases (Broken vs Fixed Controls)

| ID | Target | Action | Expected Result |
|---|---|---|---|
| TC-01 | `demo/broken/index.html` + `demo/design.png` | Scan & audit **Toggle dark mode**, **Search**, **Clear completed**, **Add task** | `4` controls flagged **Broken** (`decided_by="code"`, `tries=2`) |
| TC-02 | `demo/broken/index.html` + `demo/design.png` | Audit **About** & **Delete Review design mockup** | Both **Works** (Gemma 4 `ai` when healthy; code-evidence fallback `code` on `503`/`504`) |
| TC-03 | `demo/fixed/index.html` + `demo/design.png` | Scan & audit all primary controls | Zero dead-button false positives on working buttons |
| TC-04 | Any URL + unrelated screenshot | Start scan | Rejected at startup with design mismatch message; no control overlays displayed |
| TC-05 | Any target with long page | Set `batch_offset` past total count | Resets safely to `0` with warning (never displays `17–16/16`) |
| TC-06 | `/sample` | Open offline with backend stopped | Renders `2 of 6 tested controls passed`, filters, lightbox `Escape`, zero API requests |
| TC-07 | Running audit | Click **Cancel** mid-run | Stops remaining controls, preserves completed results, frees audit slot |
| TC-08 | Control with `Unclear` status | Edit expected behavior + setup steps → **Re-audit** | Re-runs only that control, updates result & totals |

---

## 6. Related Documents

- [DEVELOPMENT_GUIDE.md](./DEVELOPMENT_GUIDE.md)
- [FEATURE_SPECIFICATION.md](./FEATURE_SPECIFICATION.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [REQUIREMENTS_TRACEABILITY.md](./REQUIREMENTS_TRACEABILITY.md)
