# UI Components Inventory — UIAutopsy

Inventory of all frontend components under `frontend/components/`, verified directly from source code.

## Table of Contents
1. [Shared Components (`frontend/components/`)](#1-shared-components)
2. [Workspace Components (`frontend/components/workspace/`)](#2-workspace-components)
3. [Component Composition Map](#3-component-composition-map)
4. [Reusability & Technical Notes](#4-reusability--technical-notes)
5. [Related Documents](#5-related-documents)

---

## 1. Shared Components

| Component | File (Lines) | Props / Key Inputs | State / Side Effects | Responsibility |
|---|---|---|---|---|
| **`AuthImage`** | `AuthImage.tsx` (144) | `auth`, `runId`, `imageName`, `alt`, `className?`, `onClick?` | `src`, `error`; module-level `blobCache` (max `160` URLs) + `inflightCache` | Fetches protected PNG/JPEG via `fetchProtectedImageUrl()` with auth headers, deduplicates concurrent fetches, revokes oldest blob URLs on eviction, renders loading/error fallbacks |
| **`Icons`** | `Icons.tsx` (636) | `size?`, `className?`, `variant?` (`BrandMark`) | Stateless | Custom inline SVG icons (`BrandMark`, `IconCheckCircle`, `IconCancel`, `IconHelp`, `IconVisibilityOff`, `IconSpark`, `IconShield`, pixel clusters, `Question3D`, `Shield3D`, etc.) |
| **`LandingMotion`** | `LandingMotion.tsx` (91) | None | `barRef`, scroll listener + `IntersectionObserver` | Top `4px` amber scroll-progress bar (`scaleX` GPU transform) and `[data-reveal]` scroll animations respecting `prefers-reduced-motion` |
| **`LoadingDots`** | `LoadingDots.tsx` (12) | `className?` | Stateless CSS animation | Renders sequential blinking `...` indicator (`aria-hidden="true"`) |
| **`ThemeToggle`** | `ThemeToggle.tsx` (71) | `className?`, `compact?` | `theme` (`"dark"\|"light"`), `mounted` | Reads/writes `localStorage["uiautopsy_theme_v1"]` and updates `data-theme` on `<html>` |

---

## 2. Workspace Components

All styled by `frontend/components/workspace/workspace.module.css` (2,824 lines).

| Component | File (Lines) | Key Props | State / Responsibilities |
|---|---|---|---|
| **`AccessModal`** | `AccessModal.tsx` (150) | `initialMode`, `errorMsg?`, `noticeMsg?`, `onConfirm`, `onClose`, `confirmLabel?` | Local `mode` (`code`\|`user_key`), `value`, `localError`. Validates non-empty code or key (`len >= 10`, no whitespace). Never writes to `localStorage`. Displays `/sample` fallback link on errors. |
| **`AuditSetupNodes`** | `AuditSetupNodes.tsx` (269) | React Flow custom node `data` | Exports custom React Flow node renderers used on `/audit` (setup form node, progress node, snapshot/slice nodes, missing-control nodes — rendered directly inside the pan/zoom canvas). |
| **`BottomInputBar`** | `BottomInputBar.tsx` (352) | `note`, `selectedLabel`, `attachedImages`, `attachedCode`, `selectedCount`, `brokenCount`, `busy`, `panelOpen?`, `chatMessages`, `chatOpen`, `chatBusy`, `onStartAudit?`, `onFixSelected`, `onFixAllBroken`, `onSubmitChat`, `onRetryChat`, etc. | `fileRef`, `threadEndRef`. Renders floating action pills (`Start audit`, `Chat (N)`, `Fix selected`, `Fix all broken`, `View fix plan`), expandable Gemma 4 chat thread with copy & resend buttons, context/attachment chips, and file picker (`image/png,image/jpeg` + code extensions). |
| **`CanvasControls`** | `CanvasControls.tsx` (87) | `showMinimap`, `onToggleMinimap`, `onTidy`, `onFit?` | Uses React Flow `useReactFlow()` + `useViewport()`. Renders zoom in, live `%` readout, zoom out, fit view, tidy layout, and minimap toggle. |
| **`ControlCardNode`** | `ControlCardNode.tsx` (303) | React Flow node `data` (`control`, `plan`, `result`, `status`, `selected`, `checked`, `custom`, etc.) | Renders numbered control card (`#01`), role, accessible name, size/dimension hint, before/after `AuthImage` thumbnails, `StatusPill`, `CODE`/`AI` tag, `CUSTOM`/`RISKY` stamps, and selection checkbox. Guards `count > 0` before displaying batch ranges. |
| **`DetailPanel`** | `DetailPanel.tsx` (787) | `mode` (`control`\|`missing`\|`all_fix`), `control?`, `allControls?`, `plan?`, `result?`, `status`, `activeTab` (`overview`\|`evidence`\|`steps`\|`fix`), overrides, `canEditExpected`, `canRetest`, `retesting`, `fixData`, `fixLoading`, `fixError`, `auth`, `auditId`, callbacks | Local drafts (`draftExpected`, `draftPurpose`, `draftSteps`, `savedFlag`, `expandedGroup`). 4-tab right inspector: **Overview** (editors, Reset/Save/Re-audit, Before/After proof, verdict), **Evidence** (actions log, diffs, errors), **Steps** (0–6 add/edit/remove setup steps referencing other controls), **Fix** (per-control or grouped fix suggestions, copy prompt). |
| **`DotGridLayer`** | `DotGridLayer.tsx` (42) | `litRef`, `gap=22`, `dotSize=2.2` | Uses `useViewport()` to lock a dual radial dot grid (`--dot-base` + cursor-masked `--dot-lit`) to React Flow pan & zoom. |
| **`WorkspaceSidebar`** | `WorkspaceSidebar.tsx` (54) | `active` (`canvas`\|`new`\|`results`\|`history`\|`settings`), `historyCount?`, `onSelect` | Left icon rail with hover tooltips and history count badge (`9+` cap). |
| **`WorkspaceTopNav`** | `WorkspaceTopNav.tsx` (103) | `targetUrl`, `onUrlChange`, `onUrlEnter`, `statusLabel`, `statusKind`, `canExport`, `onExport`, `onDoneClick?` | Top bar with brand link to `/`, editable target URL input, status badge (`LoadingDots` when running; clickable `DONE` button returns to New Audit), `Export` button, and `ThemeToggle`. |

---

## 3. Component Composition Map

- **`/` (`app/page.tsx`):** `LandingMotion`, `ThemeToggle`, `Icons` (`BrandMark`, pixel clusters, 3D icon SVGs).
- **`/sample` (`app/sample/page.tsx`):** `ThemeToggle`, `Icons` (local `StatusBadge` helper; does **not** use `AuthImage` because PNGs are public static files in `public/sample/`).
- **`/audit` (`app/audit/page.tsx`):** Orchestrates `ReactFlow`, `DotGridLayer`, `WorkspaceTopNav`, `WorkspaceSidebar`, `CanvasControls`, `AuditSetupNodes`, `ControlCardNode`, `DetailPanel`, `BottomInputBar`, `AccessModal`, `AuthImage`, `ThemeToggle`, `Icons`, plus inline Session History drawer, Settings drawer, Export menu, and screenshot lightbox.

See [diagrams/component-relationships.md](./diagrams/component-relationships.md).

---

## 4. Reusability & Technical Notes

- **Well-factored:** `AuthImage`, `ThemeToggle`, `LoadingDots`, `DotGridLayer`, `CanvasControls`, `WorkspaceTopNav`, `WorkspaceSidebar`.
- **Tightly coupled / large:** `DetailPanel.tsx` (787 lines) handles 3 modes and 4 tabs in one file; `frontend/app/audit/page.tsx` (2,641 lines) mixes polling, React Flow layout, drawers, history storage, export actions, and modal orchestration.
- **No unit/component test files** exist for frontend components (only `tsc --noEmit` and `next build`).

---

## 5. Related Documents

- [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md)
- [PAGE_SPECIFICATIONS.md](./PAGE_SPECIFICATIONS.md)
- [WIREFRAME_SPECIFICATION.md](./WIREFRAME_SPECIFICATION.md)
- [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md)
