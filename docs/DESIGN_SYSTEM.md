# Design System — UIAutopsy (3D Halftone Editorial-Pixel)

Verified directly from `frontend/app/globals.css`, `frontend/app/layout.tsx`, `frontend/components/ThemeToggle.tsx`, and `frontend/components/LoadingDots.tsx`.

## Table of Contents
1. [Visual Identity & Philosophy](#1-visual-identity--philosophy)
2. [Color Palette (Dark & Light Themes)](#2-color-palette-dark--light-themes)
3. [Typography](#3-typography)
4. [Geometry, Borders, Elevation & Spacing](#4-geometry-borders-elevation--spacing)
5. [Core Component Styles](#5-core-component-styles)
6. [Status & Verdict Indicators](#6-status--verdict-indicators)
7. [Dithered Halftone Utilities & Assets](#7-dithered-halftone-utilities--assets)
8. [Motion & Accessibility](#8-motion--accessibility)
9. [Related Documents](#9-related-documents)

---

## 1. Visual Identity & Philosophy

UIAutopsy uses a **3D Halftone** editorial-pixel design language (comment in `globals.css` notes inspiration from `design-systems/halftone-dark/DESIGN.md`):
- **Zero border radius (`--radius: 0px`)** applied globally (`* { border-radius: 0px; }`).
- **Sharp heavy outlines + 6px bottom-edge block depth** (`.block-card { border-bottom-width: 6px !important; }`).
- **High-contrast semantic verdict badges** always paired with an icon and text label (never color alone).
- **Dark-first with full Light mode parity** via `:root[data-theme="light"]`, toggled via `ThemeToggle` and persisted in `localStorage["uiautopsy_theme_v1"]` (inline `<script>` in `layout.tsx` prevents FOUC before hydration).

---

## 2. Color Palette (Dark & Light Themes)

### Surface & Neutral Tokens
| CSS Variable | Dark (`:root`) | Light (`data-theme="light"`) | Role |
|---|---|---|---|
| `--surface` | `#181818` | `#f4f0e6` | Page / canvas background |
| `--on-surface` | `#f5f2eb` | `#141412` | Primary text |
| `--surface-container-low` | `#222222` | `#fffdf7` | Elevated cards / panels |
| `--surface-container` | `#1e1e1e` | `#ede7d9` | Subtle containers / thumbnails |
| `--surface-container-high` | `#2e2e2e` | `#e2dbca` | Chips / code tags / hover fills |
| `--on-surface-variant` | `#b5b2aa` | `#4f4b43` | Secondary/muted text |
| `--outline` | `#101010` | `#101010` | Hard editorial borders |
| `--outline-variant` | `#3d3d38` | `#9e9788` | Subtle dividers / muted borders |
| `--btn-border` | `#52524b` | `#101010` | Button borders |
| `--disabled-bg` / `--disabled-text` | `#232320` / `#7d7a72` | `#e2dbca` / `#6e6a60` | Disabled inputs & buttons |
| `--dot-base` / `--dot-lit` | `#3a3a35` / `#d8d4c8` | `#c2bba9` / `#181818` | React Flow `DotGridLayer` dots |
| `--shadow-color` | `#090909` | `#101010` | Hard drop-shadow accent |
| `--overlay-bg` | `rgba(16, 16, 16, 0.78)` | `rgba(244, 240, 230, 0.82)` | Modal/lightbox backdrops |

### Brand & Semantic Tokens
| Token | Hex | Foreground (`--on-*`) | Semantic Usage |
|---|---|---|---|
| `--primary` / `--coral` | `#d45d47` | `#101010` | Primary hero block, **Broken** status, risky accent |
| `--secondary` / `--amber` | `#e9b63b` | `#101010` | Active CTAs, focus outline, **Unclear** status, Export |
| `--tertiary` / `--cyan` | `#7cb5c8` | `#101010` | **Works** status, secondary accent, saved fix plan |
| `--violet` | `#5a4ae3` | `#ffffff` | Verdict block showcase, AI/decided-by tag |
| `--not-found` | `#2e2e2e` (Dark) / `#e2dbca` (Light) | `#f5f2eb` / `#141412` | **Not found** (missing from live DOM) |

### Contextual Tints & Text Contrast Tokens
| Variable | Dark | Light | Role |
|---|---|---|---|
| `--amber-tint` / `--amber-tint-hover` | `#2a210b` / `#241d0c` | `#fcf0cc` / `#f7e4ad` | Notice banners, highlighted controls |
| `--error-tint` | `#2b1714` | `#f9dfd9` | Inline error alerts |
| `--error-text` | `#f3a698` | `#8c2614` | Accessible error text |
| `--amber-accent-text` | `#e9b63b` | `#7c5600` | High-contrast amber text |
| `--cyan-accent-text` | `#7cb5c8` | `#155c72` | High-contrast cyan text |

---

## 3. Typography

Loaded via `next/font/google` in `frontend/app/layout.tsx`:
- **Display Font (`--font-display`):** `Kanit` (`weight: ["800"]`, `style: ["normal", "italic"]`) — bold uppercase italic headings (`UI AUTOPSY`, `HOW IT WORKS`, `AUDIT REPORT`).
- **Body & UI Font (`--font-body`):** `Spline Sans Mono` (`weight: ["400", "700"]`, fallback `ui-monospace, SFMono-Regular, Menlo, monospace`).
- **Global base:** `font-size: 13px`, `line-height: 20px`.
- **Inline `<code>`:** `0.92em`, `padding: 1px 5px`, `--surface-container-high` background, `1px solid var(--outline-variant)`.

---

## 4. Geometry, Borders, Elevation & Spacing

- **Border Radius:** `0px` everywhere (sharp pixel-editorial corners).
- **Borders:** `1px` for fine internal dividers and inputs; `2px` for cards, modals, badges, and buttons; `6px` bottom border (`.block-card`) for tactile keycap depth.
- **No Gaussian blurs:** Depth is expressed via hard solid borders and solid `--shadow-color` offsets, not fuzzy SaaS drop shadows.
- **Motion:** `--motion-state: 90ms ease-out` for micro-states; `uiDotBlink` (`1.2s`) for sequential `LoadingDots` (`0.22s`, `0.44s` delays).

---

## 5. Core Component Styles

- **Buttons:** Rectangular `0px` radius, crisp border (`--btn-border` or `--outline`), uppercase/bold mono labels, amber fill for primary action (`Start audit`, `Export`, `Continue & Scan`). Focus ring: `2px solid var(--amber)` with `2px` offset.
- **Forms / Inputs:** Monospace, bordered sharp rectangles with `--surface-container` fills; character limits shown in labels (`29/240`, `123/320`).
- **Cards:** `--surface-container-low` fill, sharp borders, numbered badges (`#01`, `#02`), status-colored top/border accents on evaluated cards.
- **Navigation:**
  - Landing: single-row top navbar inside the coral hero block.
  - Workspace (`/audit`): fixed top URL/status bar (`WorkspaceTopNav`), narrow icon rail left sidebar with tooltips (`WorkspaceSidebar`), floating zoom/fit/tidy/minimap dock (`CanvasControls`), floating centered chat dock (`BottomInputBar`), right slide-over inspector (`DetailPanel`).
  - Sample (`/sample`): compact sticky top bar with `Sample report` stamp, theme toggle, Home, and Run CTA.

---

## 6. Status & Verdict Indicators

Always combine **icon + text label + background token**:

| Verdict | Background | Text | Icon (`Icons.tsx`) | Secondary Tag |
|---|---|---|---|---|
| **Works** | `--works` (`#7cb5c8`) | `#101010` | `IconCheckCircle` | `AI` or `CODE` |
| **Broken** | `--broken` (`#d45d47`) | `#101010` | `IconCancel` | `AI` or `CODE` |
| **Unclear** | `--unclear` (`#e9b63b`) | `#101010` | `IconHelp` | `AI` or `CODE` |
| **Not found** | `--not-found` | `--on-not-found` | `IconVisibilityOff` | Missing in DOM |

Additional card badges: `RISKY` (amber warning badge when `plan.risky === true`), `CUSTOM` (when user edited purpose/expected/setup steps), and `SKIPPED` (not selected for the run).

---

## 7. Dithered Halftone Utilities & Assets

- Four CSS dual-radial halftone classes (`.dither-coral`, `.dither-amber`, `.dither-cyan`, `.dither-violet`) with automatic light-mode overrides in `globals.css`.
- Static raster art (`frontend/public/art/`): `arrow-3d.png`, `banner-amber.jpg`, `banner-coral.jpg`, `banner-cyan.jpg`, `bolt-3d.png`, `brain-3d.png`, `eye-3d.png`, `star-3d.png`, `starburst-3d.png`.
- Brand logos (`frontend/public/logo-dark.png`, `logo-light.png`) swapped via `.brand-logo-dark` / `.brand-logo-light` CSS rules; app icons at `frontend/app/icon.png` and `apple-icon.png`.

---

## 8. Motion & Accessibility

- `prefers-reduced-motion: reduce` disables `LoadingDots` animation and immediately marks `[data-reveal]` elements visible in `LandingMotion.tsx`.
- Keyboard focus outline (`:focus-visible`) is globally enforced (`2px solid var(--amber)`).
- Modals/lightboxes set `role="dialog"`, `aria-modal="true"`, and support `Escape` close (verified on `/sample`; verify full keyboard trap behavior on `AccessModal` — listed as an improvement in [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md)).
- Dynamic status messages use `role="status"` and `role="alert"`.

---

## 9. Related Documents

- [UI_COMPONENTS.md](./UI_COMPONENTS.md)
- [PAGE_SPECIFICATIONS.md](./PAGE_SPECIFICATIONS.md)
- [WIREFRAME_SPECIFICATION.md](./WIREFRAME_SPECIFICATION.md)
- [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md)
