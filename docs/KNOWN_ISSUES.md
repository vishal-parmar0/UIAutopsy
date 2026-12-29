# Known Issues, Technical Debt & Unverified Behaviors — UIAutopsy

Honest inventory of every confirmed gap, technical debt item, external issue, and unverified area in the current repository.

## Table of Contents
1. [Confirmed Bugs & Config Drift](#1-confirmed-bugs--config-drift)
2. [Security Concerns](#2-security-concerns)
3. [Performance & Scalability Limits](#3-performance--scalability-limits)
4. [Technical Debt & Code Hygiene](#4-technical-debt--code-hygiene)
5. [External / Operational Issues](#5-external--operational-issues)
6. [Unverified Behaviors](#6-unverified-behaviors)
7. [Related Documents](#7-related-documents)

---

## 1. Confirmed Bugs & Config Drift

| ID | Issue | Evidence | Impact |
|---|---|---|---|
| KI-01 | **`TRUST_PROXY_HEADERS` is ignored** | Listed in `.env.example` (line 10), but absent from `backend/app/config.py` and `backend/app/main.py` | Behind Render/Railway reverse proxies, every visitor shares the proxy's `request.client.host` rate-limit bucket |
| KI-02 | **No concurrency slot on `/scan` & `/scans`** | `try_acquire_audit_slot()` is only called in `/audits` (`main.py:1257`) and `/retest` (`main.py:1446`) | Multiple concurrent scan requests can launch simultaneous Chromium contexts, risking OOM in low-RAM containers |
| KI-03 | **Stale `/demo/broken` path references in Sample Report** | `frontend/lib/sampleReport.json` (`sourceNote`, `url`) and `frontend/app/sample/page.tsx` still display `/demo/broken` after `demo/` moved out of `frontend/public/` | Cosmetic mismatch; `/sample` still renders fine offline |
| KI-04 | **`check_owner_hash()` allows empty `expected_hash`** | `backend/app/security.py:139` returns `True` if `not expected_hash` | Retained for unit-test compatibility; should fail closed in production |
| KI-05 | **Unused frontend API exports** | `runScan()` in `frontend/lib/api.ts` (sync `/scan`) and `buildFixPrompt()` in `ReportExport.ts` are unused (`audit/page.tsx` uses `startScanJob()`; `/sample` uses a local `buildFixPrompt()`) | Dead/unused code |
| KI-06 | **HTML export omits screenshots** | `frontend/lib/ReportExport.ts` outputs text-only HTML without embedded before/after images | Exported HTML lacks visual proof |

---

## 2. Security Concerns

- **DNS rebinding TOCTOU window:** Python validates DNS in `validate_url()`, then Chromium resolves DNS separately when fetching. See [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md).
- **Shared static `ACCESS_CODE`:** No per-user quota, expiration, or revocation.
- **No server-side BYOK HTTPS enforcement:** Enforced only client-side in `frontend/lib/api.ts`.
- **Missing security response headers:** Neither FastAPI nor Next.js sets `CSP`, `X-Content-Type-Options: nosniff`, or `Referrer-Policy`.
- **Chromium `--no-sandbox`:** Standard for simple Docker containers, reduces kernel sandboxing defense-in-depth.

---

## 3. Performance & Scalability Limits

- **Single-worker / single-audit ceiling:** Uvicorn `--workers 1` and `_active_audit_id` limit audits/retests to 1 globally; `MemoryStore` prevents horizontal scaling.
- **Raw image bytes retained in RAM:** `ScanRecord` keeps raw `screenshot_bytes`, `design_image_bytes`, and `design_images_bytes` (up to `15 MB` per scan) in Python memory for 1 hour even after PNGs are written to disk.
- **Lazy TTL expiry only:** `cleanup_expired()` runs only when store read/write methods are called (no periodic sweep while server sits idle).
- **30-control batch cap:** Larger pages require manual `batch_offset` stepping across scans.
- **No AI response caching:** Re-scanning the same page always re-calls Gemma 4.

---

## 4. Technical Debt & Code Hygiene

- **Monolithic files:**
  - `frontend/app/audit/page.tsx` — `2,641` lines.
  - `frontend/components/workspace/workspace.module.css` — `2,824` lines.
  - `backend/app/main.py` — `1,855` lines.
  - `frontend/components/workspace/DetailPanel.tsx` — `787` lines.
- **Non-runtime root context files:** `PROJECT_CONTEXT.md` (745 KB), `PROJECT_SUMMARY.md` (53 KB), and `generate_context.py` exist in the root directory; `PROJECT_SUMMARY.md` lags behind current source code.
- **Missing linting/formatting tooling:** No ESLint/Prettier in `frontend/package.json` (`npm run lint` only runs `tsc --noEmit`); no Ruff/Mypy in `backend/requirements.txt`.
- **No frontend unit or E2E tests:** Only TypeScript compile and Next.js build run in CI.
- **Python version drift:** CI pins Python `3.12`; local `.venv` observed with Python `3.14`.
- **Auto-generated `frontend/AGENTS.md`:** Left by Next.js `16.5.3` dev mode.
- **No `.git/` history:** Git history is not present in this repository snapshot.

---

## 5. External / Operational Issues

- **Google Gemma 4 API overload (`503`/`504`):** Both `gemma-4-26b-a4b-it` and `gemma-4-31b-it` can return intermittent `503 UNAVAILABLE` / `504 DEADLINE_EXCEEDED` responses under high demand. Mitigated via `26b` ↔ `31b` failover and `evaluate_code_evidence_match()` fallback, though subtle visual judgements require healthy Gemma 4 responses.
- **Mobile `.mobileScroll` dot backdrop color:** Hard-coded `#52524c` in `workspace.module.css` does not adapt to Light theme via `var(--dot-base)`.
- **Undefined CSS variable `--font-mono`:** `.chatCountTag` references `--font-mono`, falling back to browser default monospace.

---

## 6. Unverified Behaviors

- Rendered **mobile (`390×844`)** and **tablet (`768–1024px`)** layout screenshots on `/`, `/sample`, and `/audit` (CSS rules verified in source).
- **Non-Chromium browser compatibility** (Firefox, Safari, Edge).
- **Live hosted production deployment** (Vercel + Render/Railway, HTTPS BYOK enforcement, cold-start wake timings, exact container RAM ceiling).
- **Shadow DOM / cross-origin iframe control discovery** behavior.
- **Full end-to-end live Gemma 4 run on `demo/fixed/index.html`** while both Gemma 4 models are healthy (`503`-free).
- **Keyboard focus trap & WCAG AA contrast audit** across both Dark and Light themes.

---

## 7. Related Documents

- [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md)
- [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md)
- [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md)
- [TESTING_STRATEGY.md](./TESTING_STRATEGY.md)
