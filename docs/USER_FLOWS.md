# User Flows — UIAutopsy

Textual walkthroughs matching the companion diagram [diagrams/user-journey.md](./diagrams/user-journey.md).

## Table of Contents
1. [Landing Page Journey (`/`)](#1-landing-page-journey-)
2. [Offline Sample Report Journey (`/sample`)](#2-offline-sample-report-journey-sample)
3. [Website Submission & Auth Flow (`/audit`)](#3-website-submission--auth-flow-audit)
4. [Scan Execution & Design Mismatch Handling](#4-scan-execution--design-mismatch-handling)
5. [Control Review, Selection & Audit Execution](#5-control-review-selection--audit-execution)
6. [Results Analysis & Single-Control Re-audit](#6-results-analysis--single-control-re-audit)
7. [AI Fix Plan & Contextual Chat Flow](#7-ai-fix-plan--contextual-chat-flow)
8. [Report Export & Session History Flow](#8-report-export--session-history-flow)
9. [Related Documents](#9-related-documents)

---

## 1. Landing Page Journey (`/`)
1. Visitor opens `/` (`frontend/app/page.tsx`).
2. Top scroll progress bar tracks scroll; sections reveal smoothly (`LandingMotion.tsx`) unless reduced motion is enabled.
3. Visitor reads **How It Works**, **The Core Verdicts** (Works / Broken / Unclear / Not found), **FAQ & Guarantees**, and **Tech Stack**.
4. Actions:
   - Toggle Dark/Light theme (`ThemeToggle`).
   - Anchor-jump to `#how-it-works`, `#verdicts`, `#faq`, `#stack`.
   - Click **View sample report** → `/sample`.
   - Click **Start audit ↗** → `/audit`.

## 2. Offline Sample Report Journey (`/sample`)
1. Visitor opens `/sample` (no backend health check, no auth modal, zero network calls to FastAPI).
2. Sees notice banner, snapshot thumbnail, `2 of 6 tested controls passed` headline, and 6 count cards (`Found 16`, `Tested 6`, `Works 2`, `Broken 4`, `Unclear 0`, `Not found 0`).
3. Filters cards by `All` / `Works` / `Broken` / `Unclear` / `Not found`, clicks any screenshot to enlarge in lightbox (`Escape` closes), or clicks **Copy fix prompt**.
4. Clicks **Run your own audit ↗** to transition to `/audit`.

## 3. Website Submission & Auth Flow (`/audit`)
1. On `/audit` mount, frontend calls `GET /health` (shows slow-wake notice after `2.5 s` if cold-starting).
2. User enters:
   - Target URL in the Setup card (or top nav URL bar).
   - 1–5 PNG/JPEG design screenshots (`max 5 MB` each, `15 MB` total).
   - Optional requirements note (`max 2,000` chars).
   - Optional vertical page band (`full`, `top`, `middle`, `bottom`) and `batch_offset` (resets to `0` automatically when URL changes).
3. User clicks **Start scan**.
4. If no credentials are held in React RAM, `AccessModal` opens:
   - **Access code tab** (enabled if `/health.code_enabled` is true).
   - **Own Gemma key tab** (enforces HTTPS on non-localhost origins via `assertSafeTransportForUserKey()`).
5. On submit, credentials remain strictly in React state (never written to `localStorage`/`sessionStorage`).

## 4. Scan Execution & Design Mismatch Handling
1. Frontend submits `POST /scans` (multipart form data) and polls `GET /scans/{scan_id}` (initial delay `350 ms`, then every `600 ms`).
2. Progress card displays `progress` percentage, `stage` text, elapsed timer, and `"Waiting for Gemma 4 (retrying)..."` when `waiting_for_gemma` is true.
3. Outcomes:
   - **Success (`state="done"`):** Transitions to Review canvas showing `PageSnapshot` (plus `Top`/`Middle`/`Bottom` slice nodes), up to 30 `ControlCardNode` cards, and `MissingNode` items if any. Images load via `AuthImage` with auth headers.
   - **Design Mismatch (`state="failed"`):** Displays error explaining the uploaded screenshot does not match the URL; no misleading overlays are shown; user can replace the screenshot or fix the URL.
   - **Auth failure (`401`):** Re-opens `AccessModal` on the matching tab with the server error message.
   - **Out-of-range offset:** Wraps to `0` and displays the backend `warning`.

## 5. Control Review, Selection & Audit Execution
1. User searches/filters controls and picks which controls to test (`All`, `Safe only`, `Deselect all`, or card checkboxes).
2. Clicking any card opens `DetailPanel` (`Overview`, `Evidence`, `Steps`, `Fix`). Before auditing, user can edit **Button purpose**, **Expected behaviour**, and **Setup steps (0–6)** and click **Save**.
3. User clicks **Start audit (N)**.
4. Frontend calls `POST /audits` with `scan_id`, `control_ids`, and any overrides (`expected_overrides`, `purpose_overrides`, `setup_steps_overrides`), then polls `GET /audits/{audit_id}` every `1,500 ms`.
5. Each finished control updates live on the canvas with its status pill, `AI`/`CODE` badge, and before/after thumbnails.
6. Optional: User clicks **Cancel** → `POST /audits/{audit_id}/cancel` stops remaining controls, preserves completed results, and returns `state="done"`.

## 6. Results Analysis & Single-Control Re-audit
1. When audit completes, top bar displays `DONE` (clicking returns to New Audit setup) and `Export` button appears.
2. Snapshot is automatically saved into `localStorage` (`uiautopsy_history_v1`, max 15 items, 1h TTL).
3. User inspects a control in `DetailPanel`:
   - **Overview:** Purpose/expected editors, Reset/Save/Re-audit buttons, Before/After proof (click to enlarge), verdict stamp, reason, and try count.
   - **Evidence:** Actions log, measured DOM/CSS/storage/dialog/network diffs, console/page errors.
   - **Steps:** Ordered setup steps editor (0–6 `click`/`type` actions on other discovered controls).
   - **Fix:** Per-control AI fix suggestion trigger and output.
4. If user edits expectation/purpose/setup steps and clicks **Re-audit this button**, frontend calls `POST /audits/{audit_id}/retest` and updates only that control card and aggregate `totals`.

## 7. AI Fix Plan & Contextual Chat Flow
- **Fix Plan (`POST /fixes`):**
  - **Fix selected (N)** → `mode="single"` with selected control IDs.
  - **Fix all broken (N)** → `mode="all_broken"`.
  - **Ask Fix (in DetailPanel)** → `mode="single"` for active control.
  - Users can attach optional note + up to 2 images + up to 3 code files in the bottom bar. Results open in `DetailPanel` (`Fix` tab or `all_fix` mode) with **Likely cause** (flagged as guess if no code attached), **Suggested change**, **Grouped issues**, and copyable **Fix prompt**.
- **Gemma 4 Chat (`POST /chat`):**
  - Bottom dock sends message + last 8 non-error turns + active `audit_id` or `scan_id` + `selected_control_id` chip + optional attached files.
  - Errors render inside the chat thread with **Resend message** and optional **View sample report →** link (on `401`/`429`/`503`).

## 8. Report Export & Session History Flow
- **Export:** Click **Export** in top nav → choose JSON, HTML (text-only), or Copy Fix Prompt (`frontend/lib/ReportExport.ts`).
- **Session History:** Click History icon in left sidebar → lists saved snapshots from `uiautopsy_history_v1` (shows badge count). Clicking restores the snapshot on the canvas; clicking Clear deletes `uiautopsy_history_v1`. Note: Server screenshots return `No preview` if the backend run expired (> 1 h) or restarted.

## 9. Related Documents
- [PRD.md](./PRD.md)
- [PAGE_SPECIFICATIONS.md](./PAGE_SPECIFICATIONS.md)
- [WIREFRAME_SPECIFICATION.md](./WIREFRAME_SPECIFICATION.md)
- [diagrams/user-journey.md](./diagrams/user-journey.md)
