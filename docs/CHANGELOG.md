# Changelog — UIAutopsy

> [!IMPORTANT]
> **Evidence-Based Policy:** No `.git/` history directory is present in this repository snapshot. Only milestones directly supported by files on disk (`PROJECT_SUMMARY.md`, `frontend/lib/sampleReport.json`) and verified repository state are recorded below. No dates, commits, or release versions are fabricated.

## Recorded Milestones (Complete Git History Unavailable)

### Referenced Commits (Cited in `PROJECT_SUMMARY.md` only)
- Commit **`81ff0a9`** — Date `UNKNOWN`; referenced in `PROJECT_SUMMARY.md` (details unverified without Git history).
- Commit **`ee64af8`** — Date `UNKNOWN`; documented in `PROJECT_SUMMARY.md` with the following capabilities:
  - 3D Halftone Dark/Light landing page (`/`) and workspace UI.
  - Multi-image design uploads (1–5 PNG/JPEG), vertical page band (`full`/`top`/`middle`/`bottom`), scrolled viewport slices (`Top`/`Middle`/`Bottom`), and 30-control batch pagination.
  - Standalone `demo/` separation from `frontend/public/`.
  - Offline `/sample` report with 13 PNG screenshots.
  - Async polled scanning (`POST /scans`, `GET /scans/{id}`), audit cancellation (`POST /audits/{id}/cancel`), editable setup steps (`0–6`), `expects_no_change()` rule, live-filter `setup_diffs` handling, BYOK `X-User-Gemma-Key` isolation, and HMAC `owner_hash`.
  - AI Fix Plans (`POST /fixes`), contextual Chat (`POST /chat`), and 1-hour `localStorage` session history.

### Captured Sample Report Artifact
- **`2026-12-28`** (`frontend/lib/sampleReport.json` `capturedAt` field): Saved TaskBoard broken-demo audit (`16` found, `6` tested, `2` works, `4` broken, `0` unclear, `0` missing; `audit.id` `8f56ba24a958075b34dba67aa8f04721`).

### Verified Enhancements Present in Current Source (Date `UNKNOWN`)
- Out-of-range `batch_offset` protection in `collect.py`, `run.py`, `ControlCardNode.tsx`, and `audit/page.tsx` (+ regression test in `test_full_page_scan.py`).
- Gemma 4 `504`/timeout retry, automatic `gemma-4-26b-a4b-it` ↔ `gemma-4-31b-it` failover on `503`/`504`, and deterministic `evaluate_code_evidence_match()` fallback (`judge/rules.py`) for dual `503`/`504` outages.
- Startup design-vs-URL mismatch check (`DesignMismatchError`) in `understand()` before drawing/saving overlay PNGs (`prompts.py`, `parse.py`, `client.py`, `store.py`, `main.py`).
- `/chat` scan owner mismatch returned as `403 owner_mismatch`, non-dict `history` rejected with `422`, `FRONTEND_ORIGIN` trailing-slash stripping, `403 -> "forbidden"` error mapping, `localStorage` secret/JWT redaction + unique `controlStates` keys (`state.py`), and `_dump_bounded_json()` (`prompts.py`).
- Verified automated checks: `82` passing backend pytest tests across `14` test modules; frontend `tsc --noEmit` and `next build` passing.
- Complete product, architecture, visual design, responsive, engineering, and diagram documentation suite in `docs/` (`31` Markdown documents + `10` Mermaid diagrams).

## Related Documents
- [PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [DECISION_LOG.md](./DECISION_LOG.md)
