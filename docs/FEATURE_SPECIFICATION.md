# Feature Specification — UIAutopsy

Detailed specification of every **implemented** feature verified in source code. Proposed/missing items are marked explicitly.

## Table of Contents
1. [Target URL & Design Image Submission](#1-target-url--design-image-submission)
2. [Async & Sync Scanning with Mismatch Check](#2-async--sync-scanning-with-mismatch-check)
3. [Control Discovery, Slices & Pagination](#3-control-discovery-slices--pagination)
4. [Control Review, Overrides & Selection](#4-control-review-overrides--selection)
5. [Audit Execution & Hybrid Verdict Engine](#5-audit-execution--hybrid-verdict-engine)
6. [Audit Cancellation](#6-audit-cancellation)
7. [Single-Control Re-audit](#7-single-control-re-audit)
8. [AI Fix Suggestions](#8-ai-fix-suggestions)
9. [Contextual Gemma 4 Chat](#9-contextual-gemma-4-chat)
10. [Report Export & Session History](#10-report-export--session-history)
11. [Offline Sample Report & Standalone Demo](#11-offline-sample-report--standalone-demo)
12. [Access Control & BYOK](#12-access-control--byok)
13. [Theme Toggle & Motion](#13-theme-toggle--motion)
14. [Related Documents](#14-related-documents)

---

## 1. Target URL & Design Image Submission
- **Status:** Implemented & Working (`frontend/components/workspace/AuditSetupNodes.tsx`, `backend/app/main.py`, `backend/app/security.py`).
- **Inputs:** Target URL (`<= 2048` chars), 1–5 PNG/JPEG files (`images` or legacy single `image`), optional `requirements` (`<= 2000` chars), `section` (`full` | `top` | `middle` | `bottom`), `batch_offset` (`>= 0`).
- **Validation Rules:**
  - Scheme must be `http` or `https`; no `username:password` credentials.
  - Hostname must resolve; blocks cloud metadata (`169.254.169.254`, `100.100.100.200`, `fd00:ec2::254`, `metadata.google.internal`, `metadata.goog`), private, link-local, multicast, reserved, unspecified, CGNAT (`100.64.0.0/10`), and loopback unless `ALLOW_LOCAL=true`.
  - Image bytes verified via Pillow + size caps: `5 MB` per file, `15 MB` total across up to `5` images; formats `PNG` or `JPEG` (validated inside `_validate_image_upload()`).
- **Error States:** `400 bad_url`, `400 bad_input`, `413 file_too_large`, `422 invalid_data`.
- **Acceptance Criteria:** Invalid URLs or oversize/unsupported images never launch Chromium or call Gemma 4.

## 2. Async & Sync Scanning with Mismatch Check
- **Status:** Implemented & Working (`POST /scans` + `GET /scans/{scan_id}` used by UI; `POST /scan` also available for sync callers).
- **Outputs:** `ScanResponse` containing `scan_id`, `url`, `page_title`, `screenshot_image`, `slice_images` (max 3), viewport/page dimensions, `section`, `batch_offset`, `total_available_controls`, `has_more_controls`, `controls`, `omitted_controls`, `plans`, `missing`, `gemma_available`, `warning`, `controls_note`.
- **Design Mismatch Check:** `UNDERSTAND_INSTRUCTION` asks Gemma 4 for `design_matches_page` (`bool`), `match_confidence` (`"high"|"medium"|"low"`), and `mismatch_reason`. When `design_matches_page == false` with `"high"` or `"medium"` confidence, `parse_understand_reply()` raises `DesignMismatchError` immediately (no JSON repair retry). `_perform_scan()` skips saving overlays, calls `store.delete_run_files(scan_id)`, and returns `422 design_mismatch` (`/scan`) or `state="failed"` (`/scans`).
- **Error States:** Invalid BYOK key (`401 invalid_key`, no fallback); `503`/`504`/`429` or double parse failure falls back to `build_fallback_plan()` with a `warning` string; unreachable target returns `400 unreachable` (sync) or `state="failed"` (async).
- **Known Limitation:** `try_acquire_audit_slot` is NOT enforced on `/scan` or `/scans` (concurrent scans can spawn multiple Chromium contexts simultaneously).

## 3. Control Discovery, Slices & Pagination
- **Status:** Implemented & Working (`backend/app/browser/collect.py`, `backend/app/browser/run.py`).
- **Behavior:** Collects visible, enabled or disabled interactive DOM elements (`button`, `a`, `input`, `textarea`, `select`, ARIA interactive roles) with bounding box, role, accessible name, tag, `href`, `input_type`, `disabled`, and CSS/XPath-free locator. Captures up to `3` viewport slices (`Top`, `Middle`, `Bottom`) when page height exceeds viewport.
- **Batching:** Up to `MAX_CONTROLS = 30` controls per scan. If `batch_offset >= total_available_controls` (with `total_available_controls > 0`), `collect.py` resets `batch_offset` to `0` (`offset_reset=True`) and `run.py` appends a warning so the UI never displays empty out-of-range slices like `17–16/16`.
- **Acceptance Criteria:** Re-scanning after switching URLs resets `batchOffset` to `0` in `frontend/app/audit/page.tsx`.

## 4. Control Review, Overrides & Selection
- **Status:** Implemented & Working (`frontend/app/audit/page.tsx`, `frontend/components/workspace/ControlCardNode.tsx`, `DetailPanel.tsx`).
- **User Interactions:** Search controls by text, filter pills (`All`, `Works`, `Broken`, `Unclear`, `Not found`), bulk select (`All`, `Safe only` excluding `plan.risky`, `Deselect all`), toggle individual cards, click any card to inspect/edit in `DetailPanel` (`Overview`, `Evidence`, `Steps`, `Fix` tabs).
- **Editable Overrides:** `purpose` (max 240 chars UI), `expected_change` (max 320 chars UI), and `setup_steps` (0–6 steps, each `click` or `type` referencing a valid `control_id` from the same scan).
- **Validation:** Backend rejects unknown `control_id` in `control_ids` or `setup_steps_overrides` with `422 invalid_data`.

## 5. Audit Execution & Hybrid Verdict Engine
- **Status:** Implemented & Working (`POST /audits`, `GET /audits/{audit_id}`, `backend/app/browser/run.py`, `judge/rules.py`, `judge/verdict.py`, `gemma/client.py`).
- **Execution:** Single active audit slot (`try_acquire_audit_slot`), 8-minute hard timeout (`AUDIT_TIMEOUT_SECONDS = 480`). Controls run sequentially; each control opens a fresh `BrowserContext` (`1280×720`, service workers blocked, SSRF `route("**/*")` guard).
- **Pre-action noise subtraction:** Captures state twice `450 ms` apart to detect idle noise (clocks/carousels) and ignore those keys during diffing.
- **Setup steps:** Runs 0–6 steps before recording `before_snap`; filters out `"Form value "` diffs from `setup_diffs` so typing into a field does not mask a dead Search button.
- **Decision Order:**
  1. `unclear_reason` set (external link, non-web scheme, disabled, blocked request, overlay intercept, timeout, browser error) → `unclear` (`decided_by="code"`, `tries=1`).
  2. Empty `diffs`, no `setup_diffs`, and not `expects_no_change(expected_change)` → repeat once; if still empty → `broken` (`decided_by="code"`, `tries=2`).
  3. Changed screen, `setup_diffs` present, or `expects_no_change` → call `GemmaClient.judge()` (`temperature=0.0`, `ThinkingLevel.MINIMAL`, max 768px JPEG q=72).
     - Automatic failover `gemma-4-26b-a4b-it` ↔ `gemma-4-31b-it` on `503`/`504`.
     - If both Gemma 4 models fail (`503`/`504`), invoke `evaluate_code_evidence_match()` (`rules.py`), explicitly `decided_by="code"`. Covers modal/dialog (space-insensitive keyword overlap), close modal, theme toggle, URL navigation, download, new tab, dialog, textbox/searchbox, targeted delete/remove (anti-wrong-row check), clear/empty, toggle/ARIA, add/create; runtime console/page/blocked errors block auto-pass.
     - If `j1.answer == "matches"` → `works` (`ai`, `1`). If `"unsure"` → `unclear` (`ai`, `1`). If `"does_not_match"` → repeat in fresh context and call `judge()` again; two mismatches → `broken` (`ai`, `2`); disagreement or unavailable retry → `unclear` (`ai`, `2`).
- **Outputs:** `Audit` with `results`, `totals` (`found`, `tested`, `skipped`, `works`, `broken`, `unclear`, `missing`), `message` (`"N of M tested controls passed."`), `waiting_for_gemma`, `error`.

## 6. Audit Cancellation
- **Status:** Implemented & Working (`POST /audits/{audit_id}/cancel`).
- **Behavior:** Marks `audit_id` in `cancelled_audits`, cancels the `asyncio.Task` (waits up to 2.5 s), preserves all completed `results`, recomputes `totals`, sets `state="done"` and message `"Cancelled after X of Y controls (W of T tested controls passed)."`, and releases the audit slot. Calling cancel on an already `done`/`failed` audit returns it unchanged.

## 7. Single-Control Re-audit
- **Status:** Implemented & Working (`POST /audits/{audit_id}/retest`).
- **Inputs:** `control_id`, optional `purpose`, `expected_change`, `setup_steps`.
- **Behavior:** Acquires the single audit slot (`retest-{audit_id}-{control_id}`), runs `_evaluate_single_control()` with a 90 s timeout, updates that control's plan & result in place (sorted by `control_id`), and recomputes `totals`.
- **Known Limitation:** Uses the same single slot as full audits, returning `503 busy` if another audit or re-audit is active.

## 8. AI Fix Suggestions
- **Status:** Implemented & Working (`POST /fixes`).
- **Modes:** `single`, `all_broken`, `general`.
- **Attachments:** Optional `note` (`<= 2000` chars), up to `2` extra images (`5 MB` each), up to `3` code files (`100 KB` each, allowed extensions defined in `ALLOWED_CODE_EXTENSIONS`). Total model images capped at `4` (user uploads + before/after evidence).
- **Outputs:** `FixResponse` (`likely_cause`, `suggested_change`, `copy_prompt`, `grouped_issues`, `cause_is_guess`, `model`). `cause_is_guess` is enforced `True` when no code snippets were attached.

## 9. Contextual Gemma 4 Chat
- **Status:** Implemented & Working (`POST /chat`, `BottomInputBar.tsx`).
- **Inputs:** `message` (`1–2000` chars), `history` (JSON array of `{role, text}` objects; frontend sends last 8 non-error turns; non-dict items return `422`), optional `audit_id`, `scan_id`, `selected_control_id`, up to `2` images, up to `3` code files.
- **Context:** Attaches up to 20 audit results (plus before/after PNGs for `selected_control_id`) or up to 25 scan controls/plans (plus page snapshot).
- **Outputs:** `ChatResponse` (`reply` truncated to 4,000 chars, `model`, `used_context`). Owner mismatch on `audit_id` or `scan_id` returns `403 owner_mismatch`.

## 10. Report Export & Session History
- **Status:** Implemented & Working (`frontend/lib/ReportExport.ts`, `frontend/app/audit/page.tsx`).
- **Exports:** JSON download, standalone HTML download (**text-only — does not embed screenshots**), and copyable fix prompt text.
- **Session History:** Up to `15` completed audit snapshots stored in `localStorage` under `uiautopsy_history_v1`, pruned after `1` hour (`3600000 ms`). Stores zero API keys or access codes; restores snapshot metadata into `/audit`. (Protected server screenshots expire after 1 hour or on server restart.)

## 11. Offline Sample Report & Standalone Demo
- **Status:** Implemented & Working (minor stale text noted).
- **`/sample`:** Renders `frontend/lib/sampleReport.json` (captured `2026-12-28`, `16` found, `6` tested, `2` works, `4` broken, `0` unclear, `0` missing) with 13 PNG files under `frontend/public/sample/`. Zero API calls. *Drift note:* `sampleReport.json` and `sample/page.tsx` still reference `/demo/broken` (from before `demo/` was extracted out of `frontend/public/`).
- **`demo/`:** Standalone static site (`index.html`, `broken/index.html`, `fixed/index.html`, `design.png`) served separately (e.g., `python3 -m http.server 4011`).

## 12. Access Control & BYOK
- **Status:** Implemented & Working (`backend/app/main.py`, `backend/app/security.py`, `AccessModal.tsx`).
- **Modes:** `code` (`X-Access-Code` or `X-Access-Password` matched against `ACCESS_CODE` or `ACCESS_PASSWORD` via `hmac.compare_digest`) or `user_key` (`X-User-Gemma-Key`, length `>= 10`, no whitespace; HTTPS enforced client-side outside localhost).
- **Ownership:** Every scan/job/audit stores a per-process HMAC-SHA256 `owner_hash`. Mismatched access returns `403 owner_mismatch`. Auth credentials live only in React RAM on the frontend.

## 13. Theme Toggle & Motion
- **Status:** Implemented & Working (`ThemeToggle.tsx`, `LandingMotion.tsx`, `LoadingDots.tsx`).
- Persists `"dark"` / `"light"` in `localStorage` (`uiautopsy_theme_v1`) and sets `data-theme` on `<html>`.
- `LandingMotion.tsx` drives a scroll progress bar via GPU `scaleX()` and `IntersectionObserver` reveals, respecting `prefers-reduced-motion`.

## 14. Related Documents
- [API_SPECIFICATION.md](./API_SPECIFICATION.md)
- [AI_INTEGRATION.md](./AI_INTEGRATION.md)
- [BROWSER_AUTOMATION.md](./BROWSER_AUTOMATION.md)
- [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
