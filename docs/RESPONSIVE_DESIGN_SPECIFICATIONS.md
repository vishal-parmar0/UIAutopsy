# Responsive Design Specifications — UIAutopsy

Verbatim extraction of **every `@media` breakpoint** across `globals.css`, `landing.module.css`, `sample.module.css`, and `workspace.module.css`. No breakpoints or mobile rules are invented.

## Table of Contents
1. [Complete Breakpoint Inventory](#1-complete-breakpoint-inventory)
2. [Landing Page (`/`) Responsive Behavior](#2-landing-page--responsive-behavior)
3. [Sample Report (`/sample`) Responsive Behavior](#3-sample-report-sample-responsive-behavior)
4. [Audit Workspace (`/audit`) Responsive Behavior](#4-audit-workspace-audit-responsive-behavior)
5. [Accessibility & Reduced Motion Media Queries](#5-accessibility--reduced-motion-media-queries)
6. [Viewport Verification Status](#6-viewport-verification-status)
7. [Related Documents](#7-related-documents)

---

## 1. Complete Breakpoint Inventory

| Stylesheet | Query | Primary Purpose |
|---|---|---|
| `landing.module.css` | `@media (max-width: 1360px)` | Compact laptop — shrinks hero pills & bolt so they never collide |
| `landing.module.css` | `@media (max-width: 1024px)` | Tablet — stacks steps, 2-col verdicts, hides decorative corner pixel clusters |
| `sample.module.css` | `@media (max-width: 960px)` | Tablet — stacks hero row & result cards, 3-col count grid |
| `workspace.module.css` | `@media (max-width: 900px)` | Tablet/narrow — flips sidebar to bottom bar, hides URL input/labels/controlsDock |
| `landing.module.css` | `@media (max-width: 768px)` | Mobile — stacked hero, single-col grids, full-width footer buttons |
| `workspace.module.css` | `@media (max-width: 768px)` | Mobile — **replaces React Flow canvas with `.mobileScroll` card list**, `DetailPanel` becomes `78dvh` bottom sheet |
| `workspace.module.css` | `@media (max-width: 768px), (prefers-reduced-motion: reduce)` | Disables cursor-lit `.dotLayerLit` |
| `sample.module.css` | `@media (max-width: 600px)` | Phone — hides nav button text labels, 2-col count grid, stacked before/after shots |
| `workspace.module.css` | `@media (max-width: 560px)` | Small phone — stacks `AccessModal` `.choiceGrid` (`1fr 1fr` → `1fr`) |
| `globals.css`, `landing`, `workspace` | `@media (prefers-reduced-motion: reduce)` | Halts animations, reveals scroll targets immediately |

---

## 2. Landing Page (`/`) Responsive Behavior

### Desktop (`> 1360px`)
- `.heroOuter` capped at `1480px`, `.section`/`.footerWrap` capped at `1320px`.
- `.heroBlock`: `min-height: calc(100svh - 56px); max-height: 820px; padding: 28px 44px 40px`.
- Grids: Steps `3 cols`, Verdicts `4 cols`, FAQ `2 cols`.
- All 3D halftone art and stepped black/coral pixel clusters visible.

### Compact Laptop (`<= 1360px`)
- `.tagPill`: `padding: 10px 16px; font-size: 13px`.
- `.heroBolt3d`: `width: clamp(132px, 14vw, 190px); right: -8px; bottom: -48px`.

### Tablet (`<= 1024px`)
- `.verdictsGrid`: `repeat(4, 1fr)` → `repeat(2, 1fr)`.
- `.stepsGrid`: `repeat(3, 1fr)` → `1fr`.
- Hidden decorative assets: `.heroPixelTR`, `.heroPixelBL`, `.heroBracketBL`, `.coralClusterBL`, `.brain3d`, `.faqClusterBL`, `.faqBrainBR`.

### Mobile (`<= 768px`)
- **Outer / Hero:** `.heroOuter` `padding: 12px 12px 44px`. `.heroBlock`: `min-height: auto; max-height: none; padding: 20px 16px 36px; gap: 28px`.
- **Navbar:** `grid-template-columns: 1fr auto; gap: 12px`. `.wordmarkBig` `20px`. Hidden: `.wordmarkTiny`, `.navLinks`, `.navSampleLink`. `.navThemeBtn`: `36 × 36px`. `.navCta`: `height: 36px; padding: 0 14px; font-size: 12px`. `.navActions`: `gap: 8px`.
- **Hero Reordering (`flex` `order`):**
  - `order: 0`: `.navbar`
  - `order: 1`: `.heroStarburst3d` (`position: static; width: 88px; margin: -10px 0 -18px; align-self: flex-start`)
  - `order: 2`: `.heroCenter` (`padding: 0`)
  - `order: 3`: `.heroTagsWrap`
- **Hero Typography / Art:** `.heroTitle` `clamp(38px, 12.5vw, 56px); white-space: normal`. `.heroSubRow` centered, `.heroSubline` `14px`. `.tagPill` `padding: 9px 12px; font-size: 12px`. `.heroBolt3d` `width: 96px; right: 4px; bottom: -44px`.
- **Ticker:** `.tickerItem` `13px`.
- **Sections:** `.section` `padding: 36px 12px`. `.panel` `padding: 24px 16px; gap: 24px`.
- **Resized 3D Art:** `.eye3d` `82px` (`left:6; top:2`), `.arrow3d` `84px` (`left:4; top:-6`), `.star3d` `92px` (`right:4; bottom:-14`), `.question3d` `58px` (`left:6; top:-14`), `.shield3d` `58px` (`right:6; top:-14`).
- **Grids & Bars:** `.violetBlock` `padding: 16px`. `.verdictsGrid` & `.faqGrid` → `1fr`. `.stackRack` stacks vertically (`align-items: flex-start`). `.tipBar` stacks vertically (`gap: 8px; padding: 14px`, removes `.tipLabel` right border).
- **Footer:** `.footerWrap` `padding: 12px 12px 36px`. `.ctaBar` `padding: 22px 18px`. `.btnCoralPrimary` & `.btnSampleSecondary` `width: 100%`.

---

## 3. Sample Report (`/sample`) Responsive Behavior

### Desktop (`> 960px`)
- `.main` `max-width: 1240px; padding: 24px 20px 56px`.
- `.heroRow`: `1.4fr 1fr`. `.countsGrid`: `repeat(6, 1fr)`. `.cardsGrid`: `repeat(2, 1fr)`. `.shotsGrid`: `1fr 1fr`.

### Tablet (`<= 960px`)
- `.heroRow` → `1fr`.
- `.countsGrid` → `repeat(3, 1fr)`.
- `.cardsGrid` → `1fr`.

### Phone (`<= 600px`)
- `.topBar` `padding: 0 12px`.
- `.btnLabel` hidden (icon-only Home button).
- `.countsGrid` → `repeat(2, 1fr)`.
- `.shotsGrid` → `1fr` (Before stacked above After).

---

## 4. Audit Workspace (`/audit`) Responsive Behavior

### Desktop (`> 900px`)
- `.bodyRow`: horizontal flex (`58px` left rail + fluid React Flow canvas).
- `.desktopCanvasWrap`: visible; `.mobileScroll`: `display: none`.
- When `DetailPanel` (`width: min(392px, calc(100% - 28px))`) is open:
  - `.topOverlayBarPanelOpen`: `right: 420px`.
  - `.bottomDockPanelOpen`: `left: calc(50% - 178px); width: min(560px, calc(100% - 512px))`.
  - `.floatingBannerPanelOpen`: `left: calc(50% - 178px)`.
- `.controlsDock` visible bottom-left (`left: 16px; bottom: 16px`).

### Tablet / Narrow (`<= 900px`)
- **Top Nav:** `padding: 0 10px; gap: 8px`. `.brandName` `14px`. Hidden: `.urlInput`, `.sep`, `.navBtnText`. `.statusPill` `10px; padding: 3px 7px`. `.navBtn`: `34 × 34px; padding: 0`.
- **Body Layout Inversion:** `.bodyRow` → `flex-direction: column-reverse` (moves `.sidebar` to the **bottom** edge!).
- **Bottom Nav Bar (`.sidebar`):** `width: 100%; height: 54px; border-right: none; border-top: 2px solid var(--outline-variant); flex-direction: row; justify-content: space-around; padding: 0 8px`. Hidden: `.sideSpacer`, `.tooltip`, `.controlsDock`.
- **Panel-open offsets reset:** `.bottomDock` & `.bottomDockPanelOpen` → `width: calc(100% - 20px); left: 50%; bottom: 10px`. `.topOverlayBarPanelOpen` → `right: 14px`. `.floatingBannerPanelOpen` → `left: 50%`.

### Mobile (`<= 768px`)
- **Canvas → Scrollable List Swap:**
  - `.desktopCanvasWrap` → `display: none`.
  - `.mobileScroll` → `display: flex; flex-direction: column; gap: 12px; height: 100%; overflow-y: auto; padding: 12px 12px 140px` (leaves room for bottom chat dock). Uses fixed dot backdrop `radial-gradient(#52524c 1.6px, transparent 1.6px)` at `20px × 20px`.
  - `.mobileSetupGrid` stacks `.miniSetupCard` at `width: 100%`.
  - `.mobileCardsGrid` renders `1fr`, `gap: 16px`, `.ctrlCard` at `width: 100%`.
  - `.dotLayerLit` disabled.
- **Bottom Sheet `DetailPanel`:** `top: auto; left: 0; right: 0; bottom: 0; width: 100%; height: 78dvh; border-left/right/bottom: none; box-shadow: 0 -6px 0 #090909; z-index: 60`.
- **Bottom Dock:** `bottom: 10px; width: calc(100% - 16px)`.

### Small Phone (`<= 560px`)
- `AccessModal` `.choiceGrid` collapses `1fr 1fr` → `1fr`.

---

## 5. Accessibility & Reduced Motion Media Queries
- `globals.css`: `.loading-dots span` stops blinking (`opacity: 1`).
- `landing.module.css`: disables `.heroHalftoneBg`, `.heroTitle`, `.heroSubRow`, `.heroTagsWrap`, `.tickerTrack`, and all 9 floating 3D asset animations; forces `[data-reveal]` to `opacity: 1; transform: none`.
- `workspace.module.css`: disables `.dotLayerLit`, `.progressStripIndeterminate` (fixed `width: 65%`), `.ctrlCardTesting` pulse (shows solid `2px var(--amber)` border + static ring), and `.testingOrbit::before` spin.

---

## 6. Viewport Verification Status

> [!NOTE]
> All rules above are **code-verified** from the CSS Modules on disk. Rendered browser screenshots at tablet (`768–1024px`) and mobile (`390×844`) viewports have not been captured automatically (`UNVERIFIED`).

---

## 7. Related Documents
- [VISUAL_REFERENCE.md](./VISUAL_REFERENCE.md)
- [COMPONENT_VISUAL_SPECIFICATIONS.md](./COMPONENT_VISUAL_SPECIFICATIONS.md)
- [WIREFRAME_SPECIFICATION.md](./WIREFRAME_SPECIFICATION.md)
- [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md)
