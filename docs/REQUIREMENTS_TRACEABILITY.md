# Requirements Traceability Matrix — UIAutopsy

Maps every functional and key non-functional requirement from [PRD.md](./PRD.md) directly to verified source files, API endpoints, and automated tests.

## Status Key
- **Implemented** — verified in source code and active.
- **Partial** — implemented with known gap or drift.
- **Planned** — not implemented in current codebase.
- **Unverified** — code exists but runtime/visual verification incomplete.

## Matrix

| Req ID | Requirement Summary | Source Files | API Endpoints | Tests (`backend/tests/`) | Status |
|---|---|---|---|---|---|
| FR-01 | URL, 1–5 design images, requirements, section, `batch_offset` | `config.py`, `main.py`, `AuditSetupNodes.tsx` | `POST /scan`, `POST /scans` | `test_full_page_scan.py`, `test_api_and_browser.py` | Implemented |
| FR-02 | SSRF, metadata, private/loopback IP & scheme blocking | `security.py`, `browser/run.py` | `POST /scan`, `POST /scans`, `POST /audits` | `test_security.py` | Implemented (DNS TOCTOU gap noted) |
| FR-03 | Discover max 30 controls, max 3 viewport slices, offset wrap | `browser/collect.py`, `browser/run.py`, `ControlCardNode.tsx` | `POST /scan`, `POST /scans` | `test_full_page_scan.py` | Implemented |
| FR-04 | Design-vs-URL mismatch check before saving overlays | `gemma/prompts.py`, `parse.py`, `client.py`, `store.py`, `main.py` | `POST /scan`, `POST /scans` | `test_design_mismatch.py` | Implemented |
| FR-05 | Gemma 4 planning (purpose, expected, setup steps, risky, missing) | `gemma/client.py`, `parse.py`, `judge/rules.py` | `POST /scan`, `POST /scans` | `test_judge_and_parse.py`, `test_gemma_client.py` | Implemented |
| FR-06 | Async polled scanning & sync scanning | `main.py`, `frontend/lib/api.ts`, `audit/page.tsx` | `POST /scans`, `GET /scans/{id}`, `POST /scan` | `test_scan_and_chat.py` | Implemented |
| FR-07 | Review, search, filter, selection (`All`/`Safe`/`Deselect`), inline edits | `audit/page.tsx`, `DetailPanel.tsx`, `ControlCardNode.tsx` | Client UI + `POST /audits` | None (frontend) | Implemented (no UI tests) |
| FR-08 | Isolated `BrowserContext` click, noise subtraction, setup steps, diffs, redaction | `browser/run.py`, `browser/state.py` | `POST /audits`, `POST /audits/{id}/retest` | `test_api_and_browser.py`, `test_judge_and_parse.py`, `test_live_filter_setup.py`, `test_setup_steps_override.py` | Implemented |
| FR-09 | Repeat dead controls & AI `does_not_match` once; honest `unclear` | `main.py`, `judge/verdict.py` | `POST /audits` | `test_judge_and_parse.py`, `test_no_change_expectation.py` | Implemented |
| FR-10 | Strict Gemma 4 allowlist + `26b` ↔ `31b` failover on `503`/`504` | `config.py`, `gemma/client.py` | All AI routes | `test_security.py`, `test_gemma_client.py`, `test_code_evidence_fallback.py` | Implemented |
| FR-11 | Deterministic code-evidence fallback on dual `503`/`504` | `judge/rules.py`, `main.py` | `POST /audits`, `POST /audits/{id}/retest` | `test_code_evidence_fallback.py` | Implemented |
| FR-12 | Cancel active audit preserving partial results | `main.py`, `audit/page.tsx` | `POST /audits/{id}/cancel` | `test_cancel_audit.py` | Implemented |
| FR-13 | Single-control re-audit with overrides (90 s timeout) | `main.py`, `DetailPanel.tsx` | `POST /audits/{id}/retest` | `test_setup_steps_override.py` | Implemented |
| FR-14 | AI Fix Suggestions (`single`, `all_broken`, `general`, guess flag) | `main.py`, `gemma/client.py`, `DetailPanel.tsx` | `POST /fixes` | `test_fixes.py` | Implemented |
| FR-15 | Contextual Gemma 4 Chat (8 non-error turns, files, control ctx) | `main.py`, `BottomInputBar.tsx` | `POST /chat` | `test_scan_and_chat.py` | Implemented |
| FR-16 | Export JSON, HTML, and Copy Fix Prompt | `frontend/lib/ReportExport.ts` | Client-side | None | Partial (HTML is text-only) |
| FR-17 | Offline Sample Report (`/sample`, 13 PNGs, zero API calls) | `frontend/app/sample/page.tsx`, `sampleReport.json`, `public/sample/` | None (static) | None | Partial (`/demo/broken` text drift) |
| FR-18 | `localStorage` session history (15 max, 1h TTL) + theme | `audit/page.tsx`, `ThemeToggle.tsx`, `layout.tsx` | Client-side | None | Implemented |
| FR-19 | `TRUST_PROXY_HEADERS` + concurrency slot on `/scan` & `/scans` | `.env.example` (only) | `POST /scan`, `POST /scans` | None | Planned (not implemented) |
| FR-20 | Persistent DB, user accounts, multi-page crawl | N/A | N/A | N/A | Planned (future scope) |
| NFR-01 | Access code (`hmac.compare_digest`), BYOK isolation, `owner_hash` | `security.py`, `main.py`, `AccessModal.tsx`, `api.ts` | All except `/health` | `test_access_control.py`, `test_security.py` | Partial (empty `expected_hash` allows pass) |
| NFR-02 | Path-traversal image protection + 1h temp disk TTL | `security.py`, `store.py` | `GET /audits/{id}/images/{name}` | `test_api_and_browser.py`, `test_security.py` | Implemented |
| NFR-03 | Dark/Light 3D Halftone UI & mobile layout | `globals.css`, `landing.module.css`, `workspace.module.css` | N/A | None | Unverified (rendered `390×844` / tablet screenshots not captured) |
| NFR-04 | Hosted deployment (Vercel + Render/Railway) | `backend/Dockerfile`, `DEPLOY.md`, `ci.yml` | `GET /health` | CI build only | Unverified (live host not tested) |

## Related Documents
- [PRD.md](./PRD.md)
- [TESTING_STRATEGY.md](./TESTING_STRATEGY.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [DEVELOPMENT_TASKS.md](./DEVELOPMENT_TASKS.md)
