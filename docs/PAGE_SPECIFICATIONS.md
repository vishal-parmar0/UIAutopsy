# Page Specifications — UIAutopsy

Complete specification for every route verified in `frontend/app/`. Only 3 application routes exist: `/`, `/sample`, and `/audit` (plus Next.js default `/_not-found`, `icon.png`, `apple-icon.png`).

## Table of Contents
1. [Route Inventory](#1-route-inventory)
2. [Page 1: Landing Page (`/`)](#2-page-1-landing-page-)
3. [Page 2: Sample Report (`/sample`)](#3-page-2-sample-report-sample)
4. [Page 3: Audit Workspace (`/audit`)](#4-page-3-audit-workspace-audit)
5. [Related Documents](#5-related-documents)

---

## 1. Route Inventory

| Route | File | Render Mode | Backend Calls |
|---|---|---|---|
| `/` | `frontend/app/page.tsx` (505 lines) | Server Component (with client `LandingMotion` & `ThemeToggle`) | None |
| `/sample` | `frontend/app/sample/page.tsx` (327 lines) | Client Component | None (offline JSON + static PNGs) |
| `/audit` | `frontend/app/audit/page.tsx` (2,641 lines) | Client Component | All 11 FastAPI routes (except `/scan` sync, which is unused in UI) |

---

## 2. Page 1: Landing Page (`/`)

- **Purpose:** Communicate what UIAutopsy does, how verdicts work, security/privacy guarantees, and convert visitors to `/sample` or `/audit`.
- **Layout & Sections:**
  1. **Full-Viewport Coral Hero:** Single-row navbar (`UI X GEMMA 4 LAB / AUTOPSY`, anchors `How it works` / `Verdicts` / `FAQ` / `Tech stack`, `View sample report`, compact `ThemeToggle`, `Start audit ↗`), giant italic `UI AUTOPSY` title, `X LIVE BUTTON DIAGNOSTICS` subtitle, two centered rows of tag pills, floating 3D halftone starburst/bolt images and pixel clusters.
  2. **Animated Marquee Ticker:** Continuous horizontal band highlighting 7 core capabilities.
  3. **How It Works (`#how-it-works`):** 3 mosaic cards (`Show the screen` / coral, `Click every control` / amber, `Prove the verdict` / cyan) + `TIP` bar mentioning `cloudflared` and `ALLOW_LOCAL=true`.
  4. **The Core Verdicts (`#verdicts`):** Violet showcase block with 4 cards: **Works**, **Broken**, **Unclear**, **Not found**.
  5. **FAQ & Guarantees (`#faq`):** 4 numbered cards (`01 AI Engine`, `02 Hardening`, `03 Reporting`, `04 Privacy`) + `STACK // RIG` pill rack (`#stack`).
  6. **Footer CTA:** `READY TO AUTOPSY YOUR APP?` with `View sample report` and `Start audit ↗` buttons.
- **Loading / Empty / Error States:** Static SSR HTML; no API loading or error states.

---

## 3. Page 2: Sample Report (`/sample`)

- **Purpose:** Provide zero-friction, offline proof of a real TaskBoard broken-demo audit (`capturedAt: 2026-12-28`) requiring no API key or running backend.
- **Layout & Sections:**
  1. **Sticky Top Bar:** Brand link, `Sample report` stamp, `ThemeToggle`, `Home`, `Run your own audit ↗`.
  2. **Notice Banner:** Explains report was captured offline from `/demo/broken` *(note: stale path label — standalone demo lives in `demo/broken/index.html` now)*.
  3. **Hero Row:** Summary card (`2 of 6 tested controls passed`, target URL, metadata tags) + clickable captured snapshot thumbnail (`/sample/snapshot.png`).
  4. **Counts Grid (6 cards):** `Found 16`, `Tested 6`, `Works 2`, `Broken 4`, `Unclear 0`, `Not found 0`.
  5. **Toolbar:** Filter pills (`All`, `Works`, `Broken`, `Unclear`, `Not found`) + `Copy fix prompt` button.
  6. **Result Cards Grid:** Numbered card per result showing role, status badge, `Decided by Code`/`AI judgement`, tries, reason, clickable `BEFORE`/`AFTER` PNGs, and measured DOM diff list.
  7. **Lightbox Modal:** Enlarged screenshot viewer dismissed by backdrop click, Close button, or `Escape`.
- **Empty State:** When filtering by a status with 0 items (e.g., `Unclear (0)` or `Not found (0)`), displays a clear empty message.

---

## 4. Page 3: Audit Workspace (`/audit`)

- **Purpose:** End-to-end interactive diagnostic canvas managing setup, scanning, control review, audit execution, re-auditing, AI fix planning, Gemma 4 chat, session history, settings, and exports.
- **Persistent Shell:**
  - `WorkspaceTopNav` (URL bar, status pill / `DONE` reset button, `Export`, `ThemeToggle`).
  - `WorkspaceSidebar` (`Canvas`, `New audit`, `Results`, `Session history` with count badge, `Settings`).
  - `DotGridLayer` (React Flow synchronized dot grid).
  - `CanvasControls` (bottom-left zoom/fit/tidy/minimap).
  - `BottomInputBar` (bottom-center action pills + expandable Gemma 4 chat).
  - `DetailPanel` (right slide-over inspector when a card or fix plan is open).
- **Internal Workspace Screens (State Machine inside `audit/page.tsx`):**
  1. **`new` (Setup Canvas):** Interactive setup node accepting URL, 1–5 design PNG/JPEG images, optional requirements, page section (`full`/`top`/`middle`/`bottom`), `batch_offset` selector, and **Start scan**. Displays backend health status and slow-wake notice (> 2.5 s).
  2. **Scanning State:** Progress node displaying `%`, `stage` text, elapsed timer, and `"Waiting for Gemma 4..."` indicator while polling `GET /scans/{id}` every `600 ms`.
  3. **Review State (`controls` discovered):** Top floating toolbar with search box, status filter pills (`All`, `Works`, `Broken`, `Unclear`, `Not found`), and Step 2 selection box (`All`, `Safe only`, `Deselect all`, `Start audit (N)`). Canvas renders `PageSnapshot` (plus `Top`/`Middle`/`Bottom` slices), up to `30` `ControlCardNode` cards, and `MissingNode` items.
  4. **Running Audit State:** Inline progress indicator + `Cancel` button (`POST /audits/{id}/cancel`), live elapsed timer, cards updating in place as `GET /audits/{id}` polls every `1,500 ms`.
  5. **Results / Report State:** Shows `"N of M tested controls passed"`, enables `Export` (JSON / text-only HTML / Copy fix prompt), `Re-audit this button`, `Fix selected`, `Fix all broken`, and auto-saves snapshot to `uiautopsy_history_v1`.
- **Slide-over Drawers & Modals:**
  - **Session History Drawer:** Lists up to 15 snapshots from `localStorage` (1h TTL), click to restore, button to clear history.
  - **Settings Drawer:** Shows active auth mode (`Access code` vs `Own Gemma key` vs unset), button to switch/open `AccessModal`, and backend config details from `/health`.
  - **`AccessModal`:** Radio switcher for Access Code vs BYOK Gemma key, inline HTTPS/format validation, `/sample` link on error.
  - **Export Menu & Screenshot Lightbox:** Full-resolution zoom modal.
- **Loading / Empty / Error States:**
  - Loading: `LoadingDots` in buttons/status pill/chat/`AuthImage`, waking-server banner after `2.5 s`.
  - Empty: `0` controls found shows `All (0)` + `0/0` guarded snapshot (no bogus `17–16/16`); empty history/chat states show helper text.
  - Error: Inline top banner (`errorMsg`) when `screen !== "new" && !showAccessModal`, auth errors reopen `AccessModal`, chat errors include **Resend message**, and `401`/`429`/`503` errors show **View sample report →**.

---

## 5. Related Documents

- [WIREFRAME_SPECIFICATION.md](./WIREFRAME_SPECIFICATION.md)
- [UI_COMPONENTS.md](./UI_COMPONENTS.md)
- [USER_FLOWS.md](./USER_FLOWS.md)
- [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md)
