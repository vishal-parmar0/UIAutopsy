# Component Visual Specifications — UIAutopsy

Exact visual measurements, spacing, borders, shadows, typography, states, and variants for every reusable component verified directly from `frontend/components/` and CSS Modules.

## Table of Contents
1. [Top Navigation (`WorkspaceTopNav`)](#1-top-navigation-workspacetopnav)
2. [Left Icon Sidebar (`WorkspaceSidebar`)](#2-left-icon-sidebar-workspacesidebar)
3. [Canvas Controls Dock (`CanvasControls`)](#3-canvas-controls-dock-canvascontrols)
4. [Dot Grid Background (`DotGridLayer`)](#4-dot-grid-background-dotgridlayer)
5. [Setup Nodes (`AuditSetupNodes`)](#5-setup-nodes-auditsetupnodes)
6. [Control Card & Snapshot Card (`ControlCardNode`, `SnapshotCardNode`)](#6-control-card--snapshot-card)
7. [Right Inspector Panel (`DetailPanel`)](#7-right-inspector-panel-detailpanel)
8. [Bottom Prompt & Chat Dock (`BottomInputBar`)](#8-bottom-prompt--chat-dock-bottominputbar)
9. [Access Modal (`AccessModal`)](#9-access-modal-accessmodal)
10. [Drawers, Overlays, Lightbox & Progress Bars](#10-drawers-overlays-lightbox--progress-bars)
11. [Shared Utilities (`ThemeToggle`, `AuthImage`, `LoadingDots`, `LandingMotion`)](#11-shared-utilities)
12. [Related Documents](#12-related-documents)

---

## 1. Top Navigation (`WorkspaceTopNav`)
- **Container (`.topNav`):** `height: 58px`, `padding: 0 14px`, `gap: 12px`, `bg: var(--surface-container-low)`, `border-bottom: 2px solid var(--outline-variant)`, `z-index: 40`.
- **Brand (`.brandBtn`):** `BrandMark size={22}`, `gap: 9px`, `.brandName` Kanit italic `800` `16px` uppercase `letter-spacing: 0.02em`.
- **URL Input (`.urlInput`):** `width: min(420px, 100%)`, `min-width: 120px`, `padding: 5px 10px`, `font-size: 12px`, `bg: var(--surface-container)`, `border: 2px solid var(--outline-variant)`.
  - Hover: border `#5a5a52`. Focus: border `var(--amber)`. Placeholder opacity `0.72`.
- **Status Pill Variants (`.statusPill`):** `padding: 4px 10px`, `gap: 7px`, `border: 2px solid var(--outline)`, `font-size: 11px`, `font-weight: 700` uppercase, `shadow: 2px 2px 0 #090909`.
  - `ready`: `--surface-container-high` / `--on-surface` (hidden in `WorkspaceTopNav` when `statusKind === "ready"`).
  - `running`: `--amber` / `--on-amber` (appends `<LoadingDots />`, strips trailing `...`).
  - `done` (clickable `<button>` `.statusBtn`): `--cyan` / `--on-cyan`, inner highlight `inset 0 1px 0 rgba(255,255,255,0.28)`. Hover: `(-1px,-1px)`, shadow `3px`. Active: `(2px,2px)`, shadow `0`.
  - `error`: `--broken` / `--on-broken`.
- **Action Buttons (`.navBtn`):** `padding: 6px 11px`, `gap: 6px`, `font-size: 11px`, `font-weight: 700`, `border: 2px solid #52524b`, `bg: var(--surface-container)`, `shadow: 3px 3px 0 #090909, inset 0 1px 0 rgba(255,255,255,0.12)`.
  - Variant `.navBtnAmber`: `--amber` / `--on-amber`, `border-color: var(--outline)`, `inset 0 2px 0 rgba(255,255,255,0.35)`.
  - Hover: border `--amber`, `(-1px,-1px)`, shadow `4px`. Active: `(3px,3px)`, shadow `0`. Disabled: `opacity: 0.45`, shadow `1px`.

---

## 2. Left Icon Sidebar (`WorkspaceSidebar`)
- **Container (`.sidebar`):** `width: 58px`, `padding: 12px 0`, `gap: 10px`, `bg: var(--surface-container-low)`, `border-right: 2px solid var(--outline-variant)`, `z-index: 35`. (5th item `Settings` gets `marginTop: 6px` inline.)
- **Button (`.sideBtn`):** `40 × 40px`, `bg: var(--surface-container)`, `color: var(--on-surface-variant)`, `border: 2px solid var(--outline-variant)`, `shadow: 3px 3px 0 #090909`.
  - Hover: color `--on-surface`, border `--amber`, `(-1px,-1px)`, shadow `4px`.
  - Active press: `(3px,3px)`, shadow `0`.
  - Variant `.sideBtnActive`: `--amber` / `--on-amber`, `border-color: var(--outline)`, `inset 0 2px 0 rgba(255,255,255,0.35)`.
- **History Badge (`.sideBadge`):** `top: -5px; right: -5px; min-width: 17px; height: 17px; padding: 0 3px; bg: var(--cyan); color: var(--on-cyan); border: 1.5px solid var(--outline); font-size: 9px; font-weight: 800;` (`"9+"` cap).
- **Tooltip (`.tooltip`):** `left: 50px; top: 50%; transform: translateY(-50%); padding: 5px 10px; font-size: 11px; font-weight: 700; bg: var(--surface-container-high); border: 2px solid var(--outline); shadow: 3px 3px 0 #090909; z-index: 60; transition: opacity 80ms ease-out;`.

---

## 3. Canvas Controls Dock (`CanvasControls`)
- **Container (`.controlsDock`):** `position: absolute; left: 16px; bottom: 16px; padding: 5px; gap: 5px; bg: var(--surface-container-low); border: 2px solid var(--outline); shadow: 5px 5px 0 #090909; z-index: 30;`.
- **Buttons (`.ctrlBtn`):** `32 × 32px`, `bg: var(--surface-container)`, `border: 2px solid var(--outline-variant)`. Icons `16px`.
  - Hover: border `--amber`, bg `--surface-container-high`. Active press: `(2px,2px)`.
  - Variant `.ctrlBtnActive` (minimap open): `--cyan` / `--on-cyan`, border `--outline`.
- **Zoom Label (`.zoomLabel`):** `10px`, `font-weight: 700`, `padding: 2px 0`, `border-y: 1px solid var(--outline-variant)`, `tabular-nums`.

---

## 4. Dot Grid Background (`DotGridLayer`)
- **Base Layer:** `radial-gradient(circle ${radius}px at center, var(--dot-base) 98%, transparent 100%)`.
- **Cursor-Lit Layer (`.dotLayerLit`):** same pattern with `radius + 0.35px` and `var(--dot-lit)`, masked by `radial-gradient(150px circle at var(--mx) var(--my), 100% 0%, 55% 45%, 0% 100%)`, `opacity: 0 → 1` (`180ms ease-out`).
- **Props passed in `/audit`:** `gap={22}`, `dotSize={2.4}` (`default` props: `22`, `2.2`). Hidden on `<= 768px` and `prefers-reduced-motion`.

---

## 5. Setup Nodes (`AuditSetupNodes`)
All 3 cards share `.miniSetupCard`:
- **Card:** `width: 310px` (mobile `100%`), `bg: var(--surface-container-low)`, `border: 2px solid var(--outline)`, `shadow: 6px 6px 0 #090909`.
- **Header (`.miniCardHead`):** `padding: 9px 12px`, `gap: 8px`, `bg: var(--surface-container-high)`, `border-bottom: 2px solid var(--outline)`, `cursor: grab` (`grabbing` on active).
  - Step Number Badge (`.miniCardNum`): `padding: 1px 6px`, `font-size: 10px`, `font-weight: 800`, `border: 1px solid var(--outline)`.
    - `01` default: `--amber` / `--on-amber`
    - `02` `.miniCardNumCyan`: `--cyan` / `--on-cyan`
    - `03` `.miniCardNumViolet`: `--violet` / `--on-violet`
  - Title (`.miniCardTitle`): Kanit italic `800` `14px` uppercase `letter-spacing: 0.03em`.
  - Loaded Badge (`.loadedBadge`, on `02`): `--cyan` / `--on-cyan`, `10px`, `padding: 1px 6px`, `border: 1px solid var(--outline)`.
- **Body (`.miniCardBody`):** `padding: 12px`, `gap: 10px`.
  - Inputs/Selects/Textarea: `border: 2px solid var(--outline-variant)`, `padding: 7px 9px` (`.miniSelect` `6px 8px`), `12px` (`11px` select). Textarea `min-height: 60px; max-height: 150px`. Focus border `--amber`.
  - 2-col row (`.miniRow2`): `1fr 1fr`, `gap: 8px`.
  - Dropzone (`.miniDrop` + `.dither-cyan`): `border: 2px dashed var(--cyan)`, `padding: 8px`. Empty inner box `padding: 20px 10px`, `bg: var(--surface-container)`, `border: 2px solid var(--outline)`.
  - Uploaded Thumbnail Grid (`.thumbStrip`): `repeat(3, 1fr)`, `gap: 6px`, `padding: 6px`. Chip `aspect-ratio: 16/10`, `border: 2px solid var(--outline)`. Label `S1–S5`: `9px`, `amber` on `rgba(16,16,16,0.9)`. Delete button: `18×18px` top-right.
  - Ghost Button (`.miniGhostBtn`): `padding: 7px 10px`, `11px`, `border: 2px solid var(--outline-variant)`, `shadow: 3px 3px 0 #090909`. Hover border `--cyan`.
  - Permission Checkbox Box (`.miniPerm`): `padding: 9px`, `gap: 8px`, `border: 2px solid var(--outline-variant)`, `11px/16px`.
  - Primary Scan Button (`.scanPrimaryBtn`): `--amber` / `--on-amber`, `border: 2px solid var(--outline)`, `padding: 10px 14px`, `13px` `font-weight: 800`, `shadow: 4px 4px 0 #090909, inset 0 2px 0 rgba(255,255,255,0.35)`. Disabled `opacity: 0.5`.

---

## 6. Control Card & Snapshot Card

### 6.1 `ControlCardNode`
- **Card (`.ctrlCard`):** `width: 248px` (mobile `100%`), `padding: 10px`, `gap: 8px`, `bg: var(--surface-container-low)`, `border: 2px solid var(--outline-variant)`, `shadow: 5px 5px 0 var(--shadow-color)`.
- **State Variants:**
  - Default / Hover: border `--amber`.
  - `.ctrlCardWorks`: border `#3f6e7c`.
  - `.ctrlCardBroken`: border `var(--broken)`.
  - `.ctrlCardMissing`: `border-style: dashed; border-color: #5b5b54`.
  - `.ctrlCardSelected`: `border-color: var(--amber) !important; outline: 2px solid var(--amber); outline-offset: 2px;`.
  - `.ctrlCardHighlight`: border `var(--cyan)`, shadow `5px 5px 0 #090909, 0 0 0 2px rgba(124,181,200,0.45)`.
  - `.ctrlCardDimmed`: `opacity: 0.3`.
  - `.ctrlCardTesting`: transparent border + `.testingOrbit` (`inset: -3px`, rotating `conic-gradient` `1.8s linear infinite` with `#fff4c2` glint) + pulsing amber glow `testingGlowPulse`.
- **Checkbox Toggle (`.cardCheckToggle`):** `min-height: 32px`, `padding: 4px 10px 4px 6px`, `gap: 8px`, `bg: var(--surface)`, `border: 2px solid var(--outline-variant)`. Checked: `--amber-tint` bg + `--amber` border. Custom checkbox `.cardCheckboxBig`: `20×20px`, border `#75726a`, checked fill `--amber` + CSS border checkmark `6×11px` rotated `40deg`.
- **Name (`.ctrlCardName`):** `12px / 16px`, `font-weight: 700`, 2-line clamp, `min-height: 32px`.
- **Thumbnail Area (`.ctrlCardThumb`):** `height: 92px`, `bg: var(--surface)`, `border: 1px solid var(--outline-variant)`.
  - Split Before/After (`.splitThumb`): `1fr 1fr`, `gap: 2px`, bg `--outline`. `.splitPaneBroken` (`--broken`), `.splitPaneWorks` (`--works`). Corner tag `.splitTag`: `8px`, `padding: 0 4px`, `left: 3px; bottom: 3px`.
- **Footer (`.ctrlCardFoot`):** `StatusPill` (`padding: 2px 7px`, `10px`, `font-weight: 800`, `border: 1px solid var(--outline)`) + micro tags (`.microTag` `9px`, `.microTagAmber` `9px` on `--amber-tint` for `Custom`/`Risky`).

### 6.2 `SnapshotCardNode`
- **Container (`.snapshotCard`):** `width: 268px`, `border: 2px solid var(--outline)`, `shadow: 6px 6px 0 #090909`.
- **Header (`.snapshotBar`):** `padding: 7px 10px`, `10px`, `font-weight: 800`, uppercase, `bg: var(--surface-container-high)`, `border-bottom: 2px solid var(--outline)`.
- **Slice Tabs (`.sliceTabs`, shown if `slices.length > 1`):** `flex`, `border-bottom: 2px solid var(--outline)`. Tab `padding: 5px 6px`, `10px`, `font-weight: 700`; active `.sliceTabActive` `--cyan` / `--on-cyan`.
- **Body (`.snapshotBody`):** `padding: 8px`, `gap: 6px`. Image `.snapshotImg`: `height: 150px`, `object-fit: cover`, `border: 1px solid var(--outline-variant)`. Meta `10px`, ellipsis.

---

## 7. Right Inspector Panel (`DetailPanel`)
- **Container (`.detailPanel`):** `top: 12px; right: 14px; bottom: 14px; width: min(392px, calc(100% - 28px)); z-index: 44; border: 2px solid var(--outline); shadow: 7px 7px 0 #090909;`. (At `<= 768px`, becomes `78dvh` bottom sheet at `bottom: 0; z-index: 60; shadow: 0 -6px 0 #090909`.)
- **Header (`.detailHead`):** `padding: 12px 14px`, `bg: var(--surface-container-high)`, `border-bottom: 2px solid var(--outline)`. Title Kanit italic `800` `18px / 20px`.
- **Tabs (`.tabBar`):** `grid-template-columns: repeat(4, 1fr)`, `border-bottom: 2px solid var(--outline)`. Each `.tabBtn` `padding: 9px 6px`, `11px`, `font-weight: 700`, right divider `1px solid var(--outline-variant)`. Active `.tabBtnActive`: `--amber` / `--on-amber`.
- **Body (`.detailBody`):** `padding: 14px`, `gap: 14px`, `overflow-y: auto`.
  - Inline Before/After grid (`.overviewShotGrid`): `1fr 1fr`, `gap: 8px`.
  - Setup Steps Editor (`.setupEditor`): `padding: 9px`, `gap: 8px`, `border: 1px solid var(--outline-variant)`.
    - Add button `.setupAddBtn`: `height: 24px`, `padding: 0 8px`, `10px`.
    - Step card `.setupStepCard`: `padding: 7px`, `gap: 6px`.
    - Step badge `.setupStepNum`: `20 × 24px`, `--amber`.
    - Kind select `.setupSelectKind`: `width: 68px; height: 24px; 11px`.
    - Target select `.setupSelectTarget`: `flex: 1; height: 24px; 11px`.
    - Delete button `.setupDelBtn`: `24 × 24px`.
  - Fix Prompt Box (`.promptPre`): `padding: 10px`, `11px / 16px`, `max-height: 220px`, `border: 2px solid var(--outline-variant)`.

---

## 8. Bottom Prompt & Chat Dock (`BottomInputBar`)
- **Dock Wrapper (`.bottomDock`):** `bottom: 16px; left: 50%; width: min(640px, calc(100% - 170px)); gap: 8px; z-index: 34;`. Panel open: `left: calc(50% - 178px); width: min(560px, calc(100% - 512px));`.
- **Action Pills (`.bottomActions`):** right-aligned (`align-self: flex-end`), `gap: 8px`. `.dockActionBtn`: `padding: 5px 11px`, `11px`, `border: 2px solid #52524b`, `shadow: 3px 3px 0 #090909`.
  - Variants: `.dockActionAmber` (`--amber`), `.dockActionCyan` (`--cyan`, for `View fix plan`), `:disabled` (`--disabled-bg` / `--disabled-text`).
- **Chat Frame (`.chatDockFrame` when open):** `border: 2px solid var(--amber)`, `shadow: 6px 6px 0 var(--shadow-color)`.
  - `.chatPanel`: `max-height: 290px`. `.chatScroll`: `max-height: 245px`, `padding: 10px`, `gap: 8px`.
  - `.chatHead`: `padding: 8px 12px`, `border-bottom: 2px solid var(--outline)`. `.chatCloseBtn`: `28 × 28px`, `shadow: 2px 2px 0`.
  - Bubbles (`.chatBubble`): `padding: 8px 10px`, `border: 2px solid`.
    - User `.chatUser`: `--surface-container-high`, border `#5b5b52`, `align-self: flex-end`, `max-width: 88%`.
    - Assistant `.chatAssistant`: `--surface`, border `--cyan`, `align-self: flex-start`, `max-width: 94%`.
    - Error `.chatError`: `--error-tint`, border `--broken`, `align-self: flex-start`, `max-width: 94%`.
    - `.chatRetryBtn`: `height: 28px`, `padding: 0 10px`, `--amber`.
- **Prompt Bar (`.promptBar`):** `padding: 8px`, `gap: 6px`, `border: 2px solid #55554e`, `shadow: 6px 6px 0 #090909` (focus-within border `--amber`). Connected inside `.chatDockFrame` drops outer border/shadow and adds `border-top: 2px solid var(--outline-variant)`.
  - Context Chips (`.ctxChip`): `padding: 2px 7px`, `10px`, `max-width: 220px`; amber variant `.ctxChipAmber` on `--amber-tint`.
  - Attach Button (`.attachBtn`) & Send Button (`.sendBtn`): `34 × 34px`. Send button fills `--amber` (`disabled`: `--surface-container-high`, no shadow).

---

## 9. Access Modal (`AccessModal`)
- **Backdrop (`.modalBackdrop`):** `rgba(10, 10, 10, 0.82)`, `padding: 16px`, `z-index: 90`.
- **Card (`.accessModalCard`):** `width: min(520px, 95vw)`, `border: 2px solid var(--outline)`, `shadow: 8px 8px 0 #090909`.
- **Header:** reuses `.drawerHead` (`padding: 12px 16px`, `--amber` / `--on-amber`, `18px` Kanit italic `800`). Close btn `30 × 30px`.
- **Body (`.accessModalBody`):** `padding: 16px`, `gap: 12px`.
- **Choice Grid (`.choiceGrid`):** `1fr 1fr`, `gap: 10px` (collapses to `1fr` at `<= 560px`). Each `.choiceBtn`: `padding: 10px 12px`, `border: 2px solid var(--outline-variant)`, `shadow: 3px 3px 0 #090909`. Active `.choiceBtnActive`: `--amber-tint` bg, `--amber` border, `--amber-accent-text` title.

---

## 10. Drawers, Overlays, Lightbox & Progress Bars
- **Session History & Settings Drawers (`.drawer`):** `top: 14px; left: 14px; width: min(360px, calc(100% - 28px)); max-height: calc(100% - 28px); border: 2px solid var(--outline); shadow: 6px 6px 0 #090909; z-index: 48;`. Body `padding: 14px`, `gap: 10px`.
- **Top Overlay Bar (`.topOverlayBar`):** `.topOverlayGroup` `padding: 5px 8px`, `border: 2px solid var(--outline)`, `shadow: 4px 4px 0 #090909`. Search input `width: 140px; padding: 4px 8px; 11px`. Filter chips `padding: 3px 8px; 11px` (active `--amber`).
- **Step 2 Banner (`.nextStepBar`):** `--amber-tint`, `border: 2px solid var(--amber)`, `padding: 5px 8px 5px 10px`, `shadow: 4px 4px 0 #090909`.
- **Progress Strip (`.progressStrip`):** `min-height: 40px`, `padding: 6px 10px`, `border: 2px solid var(--amber)`. Track `max-width: 220px; min-width: 72px; height: 10px`. Cancel button `.cancelAuditBtn`: `padding: 3px 9px; 11px`.
- **Scan Loader Modal (`.scanLoaderCard`):** `width: min(440px, 94vw)`, `padding: 18px 20px`, `border: 2px solid var(--amber)`, `shadow: 8px 8px 0 #090909`. Track `height: 16px`.
- **Lightbox (`.lightboxInner`):** `max-width: min(1160px, 95vw); max-height: 92vh; padding: 10px; border: 2px solid var(--amber); shadow: 8px 8px 0 #090909;`. Img `max-height: 80vh; object-fit: contain`.

---

## 11. Shared Utilities
- **`ThemeToggle`:** Sun / Moon inline SVG (`14×14px`) + optional `"Light"`/`"Dark"` text (omitted when `compact` is `true` on landing navbar).
- **`AuthImage`:** Renders `<img>` with `loading="lazy"` (`cursor: zoom-in` if `onClick` passed). Error/loading states render centered box (`padding: 16px 10px`, `bg: var(--surface-container)`, `color: var(--on-surface-variant)`, `font-size: 11px`, `border: 1px solid var(--outline-variant)`).
- **`LoadingDots`:** 3 inline `<span>.` dots (`margin-left: 1px`, `font-weight: 800`, `letter-spacing: 0.04em`).
- **`LandingMotion`:** `4px` fixed amber progress bar (`top: 0`, `z-index: 90`, `scaleX`).

---

## 12. Related Documents
- [VISUAL_REFERENCE.md](./VISUAL_REFERENCE.md)
- [RESPONSIVE_DESIGN_SPECIFICATIONS.md](./RESPONSIVE_DESIGN_SPECIFICATIONS.md)
- [UI_COMPONENTS.md](./UI_COMPONENTS.md)
- [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md)
