# Architectural Decision Log — UIAutopsy

Separates **verified architectural decisions** (confirmed from current source code) from **proposed future decisions** (not yet implemented).

## Table of Contents
1. [Verified Existing Decisions](#1-verified-existing-decisions)
2. [Proposed Future Decisions (Not Implemented)](#2-proposed-future-decisions-not-implemented)
3. [Related Documents](#3-related-documents)

---

## 1. Verified Existing Decisions

### ADR-01: Gemma 4 Only (`gemma-4-26b-a4b-it`, `gemma-4-31b-it`)
- **Context:** Product requirement forbids silent replacement of Gemma 4 with Gemini or other LLM providers.
- **Decision:** Hard-enforce `ALLOWED_GEMMA_MODELS` in both `Settings.__post_init__()` (`config.py`) and `GemmaClient.__init__()` (`client.py`). Fail over only between the two Gemma 4 models on `503`/`504`.
- **Trade-offs:** Guarantees model transparency and product identity; exposes the app to Google-side Gemma 4 demand spikes (`503`/`504`), mitigated by ADR-06.

### ADR-02: No Database — Ephemeral `MemoryStore` + Temp Disk (1-hour TTL)
- **Context:** Hackathon/diagnostic tool prioritizing simplicity, zero infra cost, and visitor privacy.
- **Decision:** Keep scan/audit metadata in process RAM dicts and PNGs in `$TMPDIR/uiautopsy/` with `RUN_TTL_SECONDS = 3600`.
- **Trade-offs:** Zero DB setup and automatic data wipe; prevents horizontal scaling, forces Uvicorn `--workers 1`, and loses active runs on restart.

### ADR-03: Single Headless Chromium Instance, Fresh `BrowserContext` per Action
- **Context:** Launching a new Chromium OS process per button click wastes RAM and time; reusing one `BrowserContext` leaks cookies/storage across tests.
- **Decision:** `BrowserManager` keeps one Chromium process and opens/closes an isolated `BrowserContext` per scan and per control attempt, with `service_workers="block"` and `route("**/*")` SSRF interception.
- **Trade-offs:** Good isolation-to-RAM ratio; limits concurrency to 1 active audit at a time (`503 busy`).

### ADR-04: Hybrid Code + AI Verification with Honest `N of M` Totals
- **Context:** LLMs are slow/expensive on dead buttons and prone to overconfident "everything works" summaries.
- **Decision:** Deterministic code detects dead controls (repeated twice), `expects_no_change()`, external links, and runtime errors; Gemma 4 judges changed screens (`does_not_match` repeated once); reports always state `"N of M tested controls passed"`.
- **Trade-offs:** Cuts AI latency and false positives; adds subtle branching rules (`setup_diffs`, `expects_no_change`) that must remain well-tested.

### ADR-05: Startup Design-vs-URL Mismatch Check Inside `understand()`
- **Context:** Users accidentally uploading an unrelated screenshot for a target URL would otherwise see misleading live overlays.
- **Decision:** Prompt Gemma 4 for `design_matches_page` + `match_confidence` inside the existing `understand()` call; on `false` + `"high"`/`"medium"`, raise `DesignMismatchError` immediately (no repair retry), skip saving overlays, and delete temp files.
- **Trade-offs:** Zero extra AI round-trip latency; relies on Gemma 4 availability (cannot detect mismatches if Gemma 4 is completely down and falls back to `build_fallback_plan()`).

### ADR-06: Deterministic Code-Evidence Fallback on Dual Gemma 4 `503`/`504`
- **Context:** Both Gemma 4 models experienced live Google `503`/`504` overload spikes, turning clearly working modals/deletes into `UNCLEAR`.
- **Decision:** Invoke `evaluate_code_evidence_match()` (`judge/rules.py`) **only** when both Gemma 4 models fail with `503`/`504`, explicitly stamping `decided_by="code"` and blocking auto-pass on runtime errors.
- **Trade-offs:** Keeps common interactions testable during outages without hiding provenance; cannot verify subtle visual aesthetics or layout regressions.

### ADR-07: Dual Access Model (Shared Code or RAM-only BYOK) + HMAC `owner_hash`
- **Context:** Public hackathon demos need protection against quota abuse without user account friction.
- **Decision:** Support `X-Access-Code`/`X-Access-Password` and `X-User-Gemma-Key` (never persisted, HTTPS enforced client-side off localhost, never falls back to host key), isolating runs via per-process HMAC-SHA256 `owner_hash`.
- **Trade-offs:** Strong privacy and zero account tables; static shared access code lacks per-user quotas/expiration.

### ADR-08: Standalone `demo/` Separated from `frontend/public/`
- **Context:** Target demo apps should be audited over real HTTP just like any external site, without bloating Next.js production bundles.
- **Decision:** Host `demo/` separately (`index.html`, `broken/`, `fixed/`, `design.png`); keep `/sample` offline with static JSON + 13 PNGs.
- **Trade-offs:** Clean separation; left stale `/demo/broken` text inside `sampleReport.json` and `sample/page.tsx` (tracked as KI-03).

### ADR-09: React Flow Spatial Canvas + 3D Halftone CSS Modules
- **Context:** Visualize page snapshots and up to 30 interactive controls spatially with high visual craft and zero Tailwind/UI-kit dependencies.
- **Decision:** `@xyflow/react` `13.1.0` + custom CSS Modules + `Kanit`/`Spline Sans Mono` + Dark/Light halftone tokens.
- **Trade-offs:** Memorable visual identity and smooth pan/zoom; 30-card density hurts readability on small screens without a list-view alternative.

---

## 2. Proposed Future Decisions (Not Implemented)

- **P-ADR-01: Modularize `audit/page.tsx` and `main.py` routers** — split files past ~400 lines into feature hooks, drawers, and FastAPI APIRouters.
- **P-ADR-02: Shared concurrency semaphore across scans & audits** — extend `try_acquire_audit_slot()` to `/scan` and `/scans`.
- **P-ADR-03: Proxy-aware rate limiting (`TRUST_PROXY_HEADERS`)** — honor `X-Forwarded-For` strictly when opt-in env flag is `true`.
- **P-ADR-04: Fail-closed `check_owner_hash()`** — reject empty `expected_hash` unconditionally.
- **P-ADR-05: DNS-pinning / egress firewall** — eliminate DNS rebinding TOCTOU gap.
- **P-ADR-06: Optional Postgres + Object Storage + Redis** — adopt only if multi-worker scaling or persistent user accounts become requirements.

---

## 3. Related Documents
- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md)
- [TECH_STACK.md](./TECH_STACK.md)
- [DATABASE_DESIGN.md](./DATABASE_DESIGN.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
