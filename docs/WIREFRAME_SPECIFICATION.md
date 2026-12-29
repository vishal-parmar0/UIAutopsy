# Wireframe Specification — UIAutopsy

Text-based structural wireframes matching the implemented UI in `frontend/app/` and `frontend/components/workspace/`.

## Table of Contents
1. [Landing Page (`/`) — Desktop & Mobile](#1-landing-page---desktop--mobile)
2. [Sample Report (`/sample`)](#2-sample-report-sample)
3. [Audit Workspace — Setup Canvas (`/audit` new)](#3-audit-workspace--setup-canvas-audit-new)
4. [Audit Workspace — Review & Results Canvas](#4-audit-workspace--review--results-canvas)
5. [Audit Workspace — Mobile Responsive Layout](#5-audit-workspace--mobile-responsive-layout)
6. [Related Documents](#6-related-documents)

---

## 1. Landing Page (`/`) — Desktop & Mobile

### Desktop
```text
[================ AMBER SCROLL PROGRESS BAR (4px) ================]
+------------------------------------------------------------------+
|  CORAL HERO BLOCK (halftone bg + 3D starburst/bolt + pixels)     |
|  [Logo UI AUTOPSY]  How it works Verdicts FAQ Tech  [Sample][T][Start↗] |
|                                                                  |
|                       UI AUTOPSY                                 |
|                X LIVE BUTTON DIAGNOSTICS                         |
|     [Live URL+Shot] [Real Chromium] [DOM+Net] [4 Verdicts]       |
|       [Catches dead buttons] [Flags no-ops] [Fix prompts]        |
+------------------------------------------------------------------+
| ◆ REAL CHROMIUM CLICKS ◆ GEMMA 4 VISION ◆ CATCHES DEAD BUTTONS ◆ |
+------------------------------------------------------------------+
|  HOW IT WORKS                                                    |
|  [1. Show the screen]  [2. Click every control]  [3. Prove it]   |
|  [TIP: cloudflared tunnel / ALLOW_LOCAL=true]                    |
+------------------------------------------------------------------+
|  THE CORE VERDICTS (violet block)                                |
|  [✓ Works]  [✕ Broken]  [? Unclear]  [◌ Not found]               |
+------------------------------------------------------------------+
|  FAQ & GUARANTEES                                                |
|  [01 AI Engine]       [02 Hardening]                             |
|  [03 Reporting]       [04 Privacy]                               |
|  STACK // RIG: [Next 16][TS][FastAPI][Playwright][Gemma 4][...]  |
+------------------------------------------------------------------+
|  READY TO AUTOPSY YOUR APP?     [View sample]  [Start audit ↗]   |
+------------------------------------------------------------------+
```

### Mobile (`~390px`)
```text
+------------------------------+
| [Logo]         [T] [Start ↗] |
|         UI AUTOPSY           |
|   [Tag] [Tag] [Tag]          |
+------------------------------+
| [1. Show the screen]         |
| [2. Click every control]     |
| [3. Prove the verdict]       |
+------------------------------+
| [✓ Works]    [✕ Broken]      |
| [? Unclear]  [◌ Not found]   |
+------------------------------+
| [01] [02] [03] [04] (stack)  |
+------------------------------+
| [Start audit ↗]              |
+------------------------------+
```

---

## 2. Sample Report (`/sample`)

```text
+------------------------------------------------------------------+
| [Logo UIAUTOPSY] [Sample report]       [Theme] [Home] [Run own↗] |
+------------------------------------------------------------------+
| [i] Sample report — offline, zero API calls                      |
+--------------------------------------+---------------------------+
| 2 of 6 tested controls passed        | CAPTURED PAGE SNAPSHOT    |
| Target: http://localhost:3000/...    | [  clickable PNG thumb  ] |
+--------------------------------------+---------------------------+
| [Found 16][Tested 6][Works 2][Broken 4][Unclear 0][Not found 0]  |
+------------------------------------------------------------------+
| [All(6)][Works(2)][Broken(4)][Unclear(0)][Not found(0)] [Copy↗]  |
+------------------------------------------------------------------+
| [#01 Toggle dark mode] [Broken] [Code]  | [#02 About] [Works][AI]|
| [BEFORE PNG] [AFTER PNG]                | [BEFORE PNG][AFTER PNG]|
| Reason + measured diffs                 | Reason + measured diffs|
+------------------------------------------------------------------+
```

---

## 3. Audit Workspace — Setup Canvas (`/audit` new)

```text
+------------------------------------------------------------------+
| [Logo] / [Paste app URL (https://...)         ]   [Export][Theme]|
+----+-------------------------------------------------------------+
| [⊞]|   .  .  .  .  .  .  .  .  .  .  .  .  .  .  .  .  .  .  .  |
| [+]│           +-------------------------------------+           |
| [☑]|           |  NEW AUDIT SETUP (Canvas Node)      |           |
| [↻]|           |  Target URL: [ https://...        ] |           |
| [⚙]|           |  Design Images (1-5 PNG/JPEG)       |           |
|    |           |  Requirements (optional, 2000 ch)   |           |
|    |           |  Section: [Full|Top|Mid|Bottom]     |           |
|    |           |  Batch offset: [0 v]                |           |
|    |           |            [ Start scan ]           |           |
|    |           +-------------------------------------+           |
| [+]|                                                             |
| 92%|                                                             |
| [-]|                                                             |
| [⊡]|                 [+ | Chat with Gemma 4... | ↑]              |
+----+-------------------------------------------------------------+
```

---

## 4. Audit Workspace — Review & Results Canvas

```text
+------------------------------------------------------------------+
| [Logo] / [http://127.0.0.1:4011/broken/index.html] [DONE] [Exp][T]
+----+-------------------------------------------+-----------------+
| [⊞]| [Search..][All(16)][W(0)][B(1)][U(2)][M]  | #02 · About [X] |
| [+]│           [0 of 3 passed][All][Safe][Run] | button [UNCLEAR]|
| [☑]|                                           | [Over][Ev][St][F]|
| [↻]|  [PAGE SNAPSHOT] [#01 BKN] [#02 UNC] [#03]| Purpose (29/240)|
| [⚙]|                  [B/A img] [B/A img]      | Expected(123/320|
|    |  [#04] [#05] [#06] [#07] [#08]            | Steps (0/6) [+] |
|    |  [#09] [#10] [#11] [#12] [#13]            | [Reset][Save]   |
| [+]|  [#14] [#15] [#16]                        | [Re-audit btn]  |
| 45%|                                           | BEFORE / AFTER  |
| [-]|     [▶ Start audit][✦ Fix sel][Fix brkn]  | [img]    [img]  |
| [⊡]|     [ in About × ]                        | VERDICT         |
| [▦]|     [ + | Chat with Gemma 4...      | ↑ ] | [? UNCLEAR|CODE]|
+----+-------------------------------------------+-----------------+
```

*(Note: During active scan or audit, the top-center bar shows progress `%`, stage/elapsed time, and a `Cancel` button for active audits. Click History `[↻]` or Settings `[⚙]` to open the slide-over drawer. Click `AccessModal` triggers a centered backdrop dialog.)*

---

## 5. Audit Workspace — Mobile Responsive Layout

> Rendered mobile (`390×844`) browser screenshots are **`UNVERIFIED`** visually. Structural behavior below is verified directly from `workspace.module.css` (see [RESPONSIVE_DESIGN_SPECIFICATIONS.md](./RESPONSIVE_DESIGN_SPECIFICATIONS.md)).

- At `<= 900px`, `.urlInput`, `.sep`, `.navBtnText`, `.tooltip`, and `.controlsDock` hide, and `.sidebar` flips to a `54px` horizontal bottom navigation bar.
- At `<= 768px`, `.desktopCanvasWrap` hides and `.mobileScroll` displays a vertical single-column scrollable card list (`padding-bottom: 140px`).
- `DetailPanel` becomes a `78dvh` bottom sheet (`z-index: 60`, `box-shadow: 0 -6px 0 #090909`).
- Bottom chat dock spans near-full width (`calc(100% - 16px)` at `<= 768px`).

---

## 6. Related Documents

- [PAGE_SPECIFICATIONS.md](./PAGE_SPECIFICATIONS.md)
- [UI_COMPONENTS.md](./UI_COMPONENTS.md)
- [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md)
- [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md)
