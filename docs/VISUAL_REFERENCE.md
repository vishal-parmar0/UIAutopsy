# Visual Reference Specification — UIAutopsy

> **Source-Verified Visual Specification.** Every measurement, hex color, typography rule, border, shadow, animation, asset resolution, and coordinate below is extracted directly from:
> - `frontend/app/layout.tsx`, `globals.css`, `page.tsx`, `landing.module.css`
> - `frontend/app/sample/page.tsx`, `sample.module.css`
> - `frontend/app/audit/page.tsx`
> - `frontend/components/Icons.tsx`, `LandingMotion.tsx`, `LoadingDots.tsx`, `ThemeToggle.tsx`, `AuthImage.tsx`
> - `frontend/components/workspace/*` (`workspace.module.css`, 2,824 lines)
> - Binary image headers measured with Pillow from `frontend/public/` and `frontend/app/`.
>
> Where a runtime dimension cannot be fixed statically (such as rendered height of wrapped text or dynamic React Flow card count), it is labeled **`DYNAMIC`** or **`ESTIMATE`**.
>
> **Scope:** Authoritative visual specification of the UIAutopsy interface.

## Table of Contents
1. [Global Design Tokens & Exact Color Values](#1-global-design-tokens--exact-color-values)
2. [Typography System](#2-typography-system)
3. [Borders, Shadows, Elevation & Texture Utilities](#3-borders-shadows-elevation--texture-utilities)
4. [Interactions, Hover States, Transitions & Keyframe Animations](#4-interactions-hover-states-transitions--keyframe-animations)
5. [Complete Asset Inventory (Logos, Icons, Fonts, Images)](#5-complete-asset-inventory-logos-icons-fonts-images)
6. [Page-by-Page Visual Specifications](#6-page-by-page-visual-specifications)
   - [6.1 Landing Page (`/`)](#61-landing-page-)
   - [6.2 Offline Sample Report (`/sample`)](#62-offline-sample-report-sample)
   - [6.3 Audit Workspace (`/audit`)](#63-audit-workspace-audit)
7. [Known CSS Quirks & Inconsistencies to Preserve or Fix Intentionally](#7-known-css-quirks--inconsistencies-to-preserve-or-fix-intentionally)
8. [Visual Reference Comparison Checklist](#8-visual-reference-comparison-checklist)
9. [Related Documents](#9-related-documents)

---

## 1. Global Design Tokens & Exact Color Values

Verified from `frontend/app/globals.css`. Default theme is **Dark** (`data-theme="dark"` set by anti-FOUC inline `<script>` in `layout.tsx`). Light theme activates via `:root[data-theme="light"]`.

### 1.1 Surface, Neutral & Utility Tokens
| CSS Variable | Dark Value (`:root`) | Light Value (`[data-theme="light"]`) | Primary Usage |
|---|---|---|---|
| `--surface` | `#181818` | `#f4f0e6` | Page background, canvas background, inner wells |
| `--on-surface` | `#f5f2eb` | `#141412` | Primary body text & headings |
| `--surface-container-low` | `#222222` | `#fffdf7` | Panels, top bars, sidebars, drawers, cards |
| `--surface-container` | `#1e1e1e` | `#ede7d9` | Inputs, buttons, nested tiles, tag pills |
| `--surface-container-high` | `#2e2e2e` | `#e2dbca` | Card headers, role pills, chips, `<code>` |
| `--on-surface-variant` | `#b5b2aa` | `#4f4b43` | Descriptions, metadata, inactive tabs/chips |
| `--outline` | `#101010` | `#101010` | Primary hard border on cards/buttons/hero |
| `--outline-variant` | `#3d3d38` | `#9e9788` | Subtle borders, dividers, inactive inputs |
| `--btn-border` | `#52524b` | `#101010` | Secondary button borders |
| `--disabled-bg` | `#232320` | `#e2dbca` | Disabled button fills |
| `--disabled-text` | `#7d7a72` | `#6e6a60` | Disabled button labels |
| `--dot-base` | `#3a3a35` | `#c2bba9` | Unlit halftone dots (`landing` & `DotGridLayer`) |
| `--dot-lit` | `#d8d4c8` | `#181818` | Cursor-lit dots (`DotGridLayer`) |
| `--amber-tint` | `#2a210b` | `#fcf0cc` | Notice banners, selected checkboxes, Step 2 bar |
| `--amber-tint-hover` | `#241d0c` | `#f7e4ad` | Hover tint on interactive checkboxes/close btns |
| `--error-tint` | `#2b1714` | `#f9dfd9` | Inline error boxes & chat error bubbles |
| `--amber-accent-text` | `#e9b63b` | `#7c5600` | High-contrast amber text / IDs / labels |
| `--cyan-accent-text` | `#7cb5c8` | `#155c72` | High-contrast cyan links / accents |
| `--error-text` | `#f3a698` | `#8c2614` | Error list text in `DetailPanel` |
| `--overlay-bg` | `rgba(16, 16, 16, 0.78)` | `rgba(244, 240, 230, 0.82)` | Scan loader backdrop |
| `--shadow-color` | `#090909` | `#101010` | Dynamic hard offset shadows |

### 1.2 Brand & Semantic Tokens (Shared across Dark & Light except `--not-found`)
| Token | Background Hex | Foreground Token | Foreground Hex |
|---|---|---|---|
| `--primary` / `--coral` | `#d45d47` | `--on-primary` / `--on-coral` | `#101010` |
| `--secondary` / `--amber` | `#e9b63b` | `--on-secondary` / `--on-amber` | `#101010` |
| `--tertiary` / `--cyan` | `#7cb5c8` | `--on-tertiary` / `--on-cyan` | `#101010` |
| `--violet` | `#5a4ae3` | `--on-violet` | `#ffffff` |
| `--works` | `#7cb5c8` | `--on-works` | `#101010` |
| `--broken` | `#d45d47` | `--on-broken` | `#101010` |
| `--unclear` | `#e9b63b` | `--on-unclear` | `#101010` |
| `--not-found` (Dark) | `#2e2e2e` | `--on-not-found` (Dark) | `#f5f2eb` |
| `--not-found` (Light) | `#e2dbca` | `--on-not-found` (Light) | `#141412` |

### 1.3 Hard-Coded Colors Used Outside Variables (Exact Values)
| Where | Value | Purpose |
|---|---|---|
| Hard drop shadows (`landing`, `sample`, `workspace`) | `#090909`, `#101010` | Fixed shadow offsets (do not adapt via `--shadow-color` everywhere) |
| `.ctrlCardWorks` (`workspace.module.css`) | `#3f6e7c` | Muted cyan card border for Works |
| `.ctrlCardMissing` | `#5b5b54` | Dashed muted border for Missing cards |
| `.urlInput:hover` | `#5a5a52` | Subtle hover border |
| `.navBtn`, `.dockActionBtn` | `#52524b` | Secondary button border |
| `.promptBar` | `#55554e` | Idle prompt bar border |
| `.filterChip:hover` | `#6b6b62` | Filter chip hover border |
| `.cardCheckboxBig` | `#75726a` | Unchecked checkbox border; checkmark `#101010` |
| `.chatUser` | `#5b5b52` | User chat bubble border |
| `.lightbox`, `.modalBackdrop` | `rgba(10, 10, 10, 0.9)`, `rgba(10, 10, 10, 0.82)` | Fullscreen backdrop |
| `.splitTag`, `.thumbChipLabel`, `.thumbChipDel` | `rgba(16, 16, 16, 0.88)` / `0.9` | Dark scrim over thumbnails |
| `.testingOrbit::before` | `#fff4c2` + `rgba(233, 182, 59, 0.35)` | Bright specular glint inside amber orbit |
| `.canvasStage` MiniMap mask | `rgba(16, 16, 16, 0.72)` | React Flow `MiniMap` maskColor |
| Mobile `.mobileScroll` dot grid | `#52524c` | Fixed dot color (does not switch with `--dot-base`) |
| `Question3D` / `Shield3D` highlight sheen | `#fff3c4` (`fillOpacity: 0.7`) | Top bevel sheen |
| `Icons.tsx` `PixelBug` eyes | `#f5f2eb` | Pixel art eyes |

---

## 2. Typography System

Loaded via `next/font/google` in `frontend/app/layout.tsx`:

| Role | Font Family | CSS Variable | Loaded Weights | Loaded Styles | Fallback | `display` |
|---|---|---|---|---|---|---|
| Display / Headings | **Kanit** | `--font-display` | `800` only | `normal`, `italic` | `sans-serif` | `swap` |
| Body / UI / Code | **Spline Sans Mono** | `--font-body` | `400`, `700` | `normal` | `ui-monospace, SFMono-Regular, Menlo, monospace` | `swap` |

### 2.1 Global Base Rules (`globals.css`)
- `body`: `13px` / `20px` line-height, `-webkit-font-smoothing: antialiased`.
- `code`: `0.92em`, `padding: 1px 5px`, `background: var(--surface-container-high)`, `border: 1px solid var(--outline-variant)`.
- `:focus-visible` on `button, input, textarea, a`: `outline: 2px solid var(--amber); outline-offset: 2px;`.

### 2.2 Typographic Scale Used Across Pages
| Element | Font | Style/Weight | Size | Line-Height | Tracking | Transform |
|---|---|---|---|---|---|---|
| Landing Hero Title (`h1`) | Kanit | italic `800` | `clamp(54px, 9.4vw, 130px)` (mobile `clamp(38px, 12.5vw, 56px)`) | `0.88` | `-0.03em` | uppercase |
| Landing Hero Subline | Kanit | italic `800` | `clamp(16px, 2.2vw, 30px)` (mobile `14px`) | `1` | `-0.01em` | uppercase |
| Landing Section Title (`h2`) | Kanit | italic `800` | `clamp(34px, 4.4vw, 56px)` | `1` | `-0.02em` | uppercase |
| Sample Headline (`h1`) | Kanit | italic `800` | `clamp(28px, 4vw, 44px)` | `0.98` | default | uppercase |
| Landing CTA Title (`h2`) | Kanit | italic `800` | `clamp(26px, 3vw, 36px)` | `1.05` | default | uppercase |
| Sample Count Value | Kanit | italic `800` | `28px` (`tabular-nums`) | `1` | default | none |
| Scan Loader Pct | Kanit | italic `800` | `28px` (`tabular-nums`) | default | default | none |
| Wordmark Big / FAQ Stamp | Kanit | italic `800` | `24px` (mobile wordmark `20px`) | `0.9` / `1` | `-0.02em` | uppercase |
| Step Card Title (`h3`) | Spline Sans Mono | `700` | `22px` | `27px` | `-0.02em` | none |
| Sample Card Name / Scan Title | Kanit | italic `800` | `20px` | `22px` | default | uppercase (scan) |
| Detail Title / Drawer Title / Sample Brand | Kanit | italic `800` | `18px` | `20px` (detail) | `-0.02em` (sample brand) | uppercase (drawer) |
| Verdict Card Title (`h3`) | Spline Sans Mono | `700` | `17px` | `22px` | default | none |
| FAQ Title / Workspace Brand / Ticker Item | Spline / Kanit | `700` / italic `800` | `16px` (`ticker` mobile `13px`, brand ≤900 `14px`) | `20px` | `0.02em`–`0.04em` | uppercase (brand/ticker) |
| Hero Nav Links / CTA / Tag Pill / Desc | Spline Sans Mono | `700` / `400` | `14px` (tag compact `13px`, mobile `12px`) | `22px` (desc) / `1` (pill) | `-0.01em` (nav) | none |
| Body / Prompt / Buttons / Form Fields | Spline Sans Mono | `400` / `700` | `12px`–`13px` | `16px`–`20px` | default | none |
| Micro Badges / Tabs / Filters / Tooltips | Spline Sans Mono | `700` / `800` | `10px`–`11px` | `14px`–`16px` | `0.03em`–`0.05em` | uppercase (badges/labels) |
| Wordmark Tiny / Micro Tags / Chat Meta / Attribution | Kanit / Spline | `800` / `700` | `9px` | `1` | `0.04em` | uppercase |
| Split Thumb Tag (`BEFORE`/`AFTER`) | Spline Sans Mono | `800` | `8px` | default | `0.04em` | uppercase |

> **CSS Quirk:** `.chatCountTag` uses `font-family: var(--font-mono), monospace;`, but `--font-mono` is undefined in `layout.tsx`/`globals.css`, so it renders in the browser's generic `monospace`.

---

## 3. Borders, Shadows, Elevation & Texture Utilities

- **Global Radius:** `* { box-sizing: border-box; margin: 0; padding: 0; border-radius: 0px; }` — **100% sharp square corners everywhere**.
- **Border Thickness Hierarchy:**
  - `1px`: subtle inner separators, metadata tags, `<code>`, thumbnails, React Flow attribution, `.microTag`, `.diffsBox`, `.setupEditor`.
  - `1.5px`: `.sideBadge`.
  - `2px`: hero, panels, buttons, cards, modals, drawers, filter chips, inputs, badges.
  - `4px` bottom border: `.stackPill`.
  - `5px` bottom border: `.stackRack`, `.countCard`.
  - `6px` bottom border: `.block-card` utility (`!important`).
  - `7px` bottom border: `.stepCard`, `.verdictCard`, `.faqCard` (3D tactile keycap depth).
- **Hard Offset Shadows (zero blur):**
  - `2px 2px 0 #090909`: `.statusPill`, `.sendBtn`, `.cancelAuditBtn`, `.chatCloseBtn`, `.chatRetryBtn`, `.stackPill`.
  - `3px 3px 0 #090909` / `#101010`: `.navBtn`, `.sideBtn`, `.tooltip`, `.miniGhostBtn`, `.dockActionBtn`, `.choiceBtn`, `.tagPill`, `.wordmarkLogoBox`, `sample .btn`.
  - `4px 4px 0 #090909` / `#101010`: `.navThemeBtn`, `.navCta`, `.topOverlayGroup`, `.progressStrip`, `.floatingBanner`, `.scanPrimaryBtn`, `.stepCard`, `.verdictCard`, `.faqCard`, `.nextStepBar`, React Flow MiniMap.
  - `5px 5px 0 #090909`: `.btnCoralPrimary`, `.btnSampleSecondary`, `.ctrlCard`, `.controlsDock`, `sample .noticeBanner`, `sample .resultCard`.
  - `6px 6px 0 #090909` / `var(--shadow-color)`: `.panel`, `.ctaBar`, `.miniSetupCard`, `.snapshotCard`, `.promptBar`, `.chatDockFrame`, `.drawer`, `sample .summaryCard`, `sample .snapshotCard`.
  - `7px 7px 0 #090909`: `.detailPanel`.
  - `8px 8px 0 #090909` / `var(--shadow-color)`: `.heroBlock`, `.accessModalCard`, `.lightboxInner`, `.scanLoaderCard`.
  - `0 -6px 0 #090909`: mobile `.detailPanel` bottom sheet.
  - Text shadow on `.heroTitle`: `5px 5px 0 rgba(16, 16, 16, 0.18)` (hover: `8px 8px 0 rgba(16, 16, 16, 0.25)`).
  - Top inner bevel highlights: `inset 0 2px 0 rgba(255, 255, 255, 0.14–0.45)` on buttons/keycap cards; `inset 0 1px 0 rgba(255, 255, 255, 0.12–0.36)` on compact buttons.
- **Halftone Dither Utilities (`globals.css`, `8px × 8px`, dual radial offset `0 0, 4px 4px`, `1.5px` dot):**
  - `.dither-coral`: Dark `#2b1714` bg + `#d45d47` / `#9e3f2e`; Light `#f6ddd7` bg + `#d45d47` / `#e69a8b`.
  - `.dither-amber`: Dark `#2a210b` bg + `#e9b63b` / `#b4881f`; Light `#faecc3` bg + `#c99212` / `#e9b63b`.
  - `.dither-cyan`: Dark `#162328` bg + `#7cb5c8` / `#4f8394`; Light `#dcecf1` bg + `#428499` / `#7cb5c8`.
  - `.dither-violet`: Dark `#1e1948` bg + `#5a4ae3` / `#3f32ad`; Light `#e4e1fa` bg + `#5a4ae3` / `#9b91ee`.
- **Page Dot Backdrops:**
  - Landing `.page`: `radial-gradient(var(--dot-base) 1.25px, transparent 1.25px)` at `24px 24px`.
  - Landing `.heroHalftoneBg`: `radial-gradient(rgba(16, 16, 16, 0.16) 1.6px, transparent 1.6px)` at `16px 16px`, masked vertically (`rgba(0,0,0,0.6)` 0% → transparent 40%–62% → `rgba(0,0,0,0.52)` 100%).
  - Landing `.heroCorners`: inset `14px`, 4 L-shaped registration marks (`18px × 2px` + `2px × 18px`), `opacity: 0.42`, color `var(--outline)`.
  - Workspace `DotGridLayer`: React Flow viewport-locked `gap = 22` (`dotSize = 2.4` passed from `audit/page.tsx`; default prop `2.2`), scaled dynamically with zoom (`scaledGap = max(8, gap * zoom)`, `radius = max(0.9, dotSize * zoom / 2)`). Lit overlay uses `150px` circular mask at cursor `--mx, --my`.
  - Mobile `.mobileScroll`: `radial-gradient(#52524c 1.6px, transparent 1.6px)` at `20px 20px`.
- **Z-Index Stacking Order:**
  - Landing: `1` `.heroHalftoneBg` → `2` `.heroCorners` → `8` hero pixel clusters/bracket → `10` `.stackRack` → `12` `.heroStarburst3d` → `15` `.heroCenter`/`.heroTagsWrap` → `20` `.navbar`/`.tickerWrap` → `25` floating 3D art (bolt/eye/brain/arrow/star/question/shield) → `90` `LandingMotion` scroll bar.
  - Workspace: `0` React Flow & `DotGridLayer` → `10` `.ctrlCardTesting` → `28` `.topOverlayBar` → `30` `.controlsDock` → `34` `.bottomDock` → `35` `.sidebar` → `40` `.topNav` → `44` `.detailPanel` → `48` `.drawer` → `52` `.floatingBanner` → `55` `.scanLoaderOverlay` → `60` `.tooltip` & mobile `.detailPanel` → `90` `.modalBackdrop` → `100` `.lightbox`.
  - Sample: `30` `.topBar` → `100` `.lightbox`.

---

## 4. Interactions, Hover States, Transitions & Keyframe Animations

### 4.1 Tactile Press Mechanics
- **Raised CTA Buttons (`.navThemeBtn`, `.navCta`, `.btnSampleSecondary`, `.btnCoralPrimary`):**
  - Transition: `transform 75ms ease-out, box-shadow 75ms ease-out`.
  - `:hover`: `translate(-1px, -1px)`, shadow grows `+1px`.
  - `:active`: `translate(4px, 4px)` (or `5px, 5px` for footer CTAs), shadow collapses to `0 0 0`.
- **Workspace Toolbar Buttons (`.navBtn`, `.sideBtn`, `.scanPrimaryBtn`, `.statusBtn`, `.cancelAuditBtn`, `.chatCloseBtn`, `.chatRetryBtn`):**
  - Transition: `75–90ms ease-out`. `:hover` adds `--amber` border + `translate(-1px, -1px)`; `:active` presses into shadow (`2–3px`).
- **Cards (Landing `.stepCard`, `.verdictCard`, `.faqCard`):**
  - Transition: `140ms ease-out`.
  - `.stepCard:hover`: `translate(-3px, -4px)`, shadow `7px 8px 0`, `.bannerImg` scales `1.05` (`280ms cubic-bezier(0.22, 1, 0.36, 1)`).
  - `.verdictCard:hover`: `translate(-2px, -4px)`, shadow `7px 8px 0 #101010`, `.verdictIconBig` scales `1.08` + `rotate(-4deg)` + bg `rgba(16, 16, 16, 0.3)`.
  - `.faqCard:hover`: `translate(-2px, -3px)`, shadow `7px 7px 0`, `.faqNumStamp` flips to `--amber` / `--on-amber` + `rotate(-4deg) scale(1.06)`.
  - `.stackPill:hover`: `translate(-1px, -3px)`, border `--amber`, shadow `4px 5px 0`.
  - `.tagPill:hover`: fills `--amber` / `--on-amber`, `translate(-2px, -2px)`, shadow `5px 5px 0 #101010`.
  - `.heroTitle:hover`: `translate(-2px, -2px)`, text-shadow `8px 8px 0 rgba(16, 16, 16, 0.25)`.

### 4.2 Named Keyframe Animations
| Name | File | Duration & Easing | Transform / Effect |
|---|---|---|---|
| `uiDotBlink` | `globals.css` | `1.2s infinite ease-in-out` | Delays `0s`, `0.22s`, `0.44s`; opacity `0.18 ↔ 1` |
| `heroFadeUp` | `landing.module.css` | `620–680ms cubic-bezier(0.22,1,0.36,1)` | Delays `60/140/220ms`; `translateY(18px) → 0` |
| `tickerScroll` | `landing.module.css` | `28s linear infinite` | `translateX(0) → -50%`; pauses on hover |
| `floatBob` | `landing.module.css` | `5.2–5.8s ease-in-out infinite` | `translate3d(0,-10px,0) rotate(2deg)` |
| `floatTilt` | `landing.module.css` | `4.6s ease-in-out infinite` | `translate3d(0,-12px,0) rotate(-3deg)` |
| `floatEye` | `landing.module.css` | `6s ease-in-out infinite` | `rotate(-16deg) ↔ translateY(-9px) rotate(-12deg)` |
| `floatArrow` | `landing.module.css` | `4.8s ease-in-out infinite` | `translate3d(5px,-8px,0)` |
| `floatStar` | `landing.module.css` | `6.4s ease-in-out infinite` | `rotate(6deg) scale(1.04)` |
| `floatBrain` | `landing.module.css` | `5.6s ease-in-out 0.4s infinite` | `rotate(8deg) ↔ translateY(-8px) rotate(12deg)` |
| `progressSlide` | `workspace.module.css` | `1.2s ease-in-out infinite` | Indeterminate bar `translateX(-100%) → 260%` |
| `borderOrbitSpin` | `workspace.module.css` | `1.8s linear infinite` | Rotating conic-gradient border around active card |
| `testingGlowPulse` | `workspace.module.css` | `1.8s ease-in-out infinite` | Pulsing amber halo (`12/24px ↔ 18/34px`) |

- **Scroll Reveal (`LandingMotion.tsx`):** `[data-reveal]` starts `opacity: 0; translate3d(0,12px,0)` → `data-revealed="true"` at `threshold: 0.04`, `rootMargin: "0px 0px -10px 0px"`, transition `280ms cubic-bezier(0.22, 1, 0.36, 1)`. Stagger delays: `40ms`, `110/120ms`, `180/200ms`, `250ms`.
- **Scroll Progress Bar (`LandingMotion.tsx`):** Fixed `top: 0; height: 4px; z-index: 90; background: var(--amber); transform-origin: left center; scaleX(ratio)`.
- **Smooth Width Transitions:** `.topOverlayBar` (`right 140ms ease-out`), `.bottomDock` (`left/width 140ms ease-out`), `.floatingBanner` (`left 140ms ease-out`), `.progressStripFill` (`width 220ms ease-out`), `.scanLoaderFill` (`width 260ms ease-out`), `.progressMiniFill` (`width 180ms ease-out`), `.dotLayerLit` (`opacity 180ms ease-out`).
- **Reduced Motion:** `@media (prefers-reduced-motion: reduce)` disables all keyframes, scroll reveals, dot-grid highlight, and card orbit spin (falling back to solid `2px var(--amber)` border).

---

## 5. Complete Asset Inventory (Logos, Icons, Fonts, Images)

### 5.1 Raster Images & Brand Icons (Exact Measured Dimensions)
| Path | Natural Size | Mode | Size (bytes) | Rendered Usage |
|---|---|---|---|---|
| `frontend/app/icon.png` | `192 × 192` | RGBA | 23,002 | Next.js favicon |
| `frontend/app/apple-icon.png` | `180 × 180` | RGB | 6,010 | Apple touch icon |
| `frontend/public/logo-dark.png` | `256 × 256` | RGBA | 8,045 | `BrandMark` in Dark theme (swapped via `.brand-logo-dark`) |
| `frontend/public/logo-light.png` | `256 × 256` | RGBA | 8,134 | `BrandMark` in Light theme (swapped via `.brand-logo-light`) |
| `frontend/public/art/starburst-3d.png` | `560 × 530` | RGBA | 355,955 | Hero left floating starburst (`clamp(135px,16vw,235px)`) |
| `frontend/public/art/bolt-3d.png` | `357 × 560` | RGBA | 254,343 | Hero bottom-right bolt (`clamp(136px,15.5vw,242px)`) |
| `frontend/public/art/eye-3d.png` | `537 × 560` | RGBA | 511,626 | Sec 2 top-left eye (`clamp(110px,12vw,172px)`, `-16deg`) |
| `frontend/public/art/brain-3d.png` | `560 × 494` | RGBA | 457,104 | Sec 2 right (`54–76px`) & Sec 4 BR (`92–134px`, `+8deg`) |
| `frontend/public/art/arrow-3d.png` | `560 × 522` | RGBA | 353,445 | Sec 3 top-left (`clamp(118px,13.5vw,195px)`) |
| `frontend/public/art/star-3d.png` | `560 × 559` | RGBA | 306,471 | Sec 3 bottom-right (`clamp(135px,15vw,220px)`) |
| `frontend/public/art/banner-coral.jpg` | `900 × 506` | RGB | 70,065 | Step 1 mosaic (`aspect-ratio: 16/9`, `object-fit: cover`) |
| `frontend/public/art/banner-amber.jpg` | `900 × 506` | RGB | 103,466 | Step 2 mosaic (`aspect-ratio: 16/9`, `object-fit: cover`) |
| `frontend/public/art/banner-cyan.jpg` | `900 × 506` | RGB | 87,059 | Step 3 mosaic (`aspect-ratio: 16/9`, `object-fit: cover`) |
| `frontend/public/sample/snapshot.png` | `1280 × 720` | RGB | 47,212 | `/sample` hero snapshot |
| `frontend/public/sample/ctrl-{1,2,4,6,10,12}-{before,after}.png` | `1280 × 720` | RGB | 39,069–61,909 | `/sample` 6 before/after proof pairs (`12` files) |

### 5.2 Custom Inline SVGs (`frontend/components/Icons.tsx`, 636 lines)
- **Standard UI Icons (`viewBox="0 0 24 24"`, `stroke="currentColor"`, `strokeWidth="2.2"` except `IconSettings="2.1"`, `IconPlay` filled):**
  `IconCheckCircle` (16), `IconCancel` (16), `IconHelp` (16), `IconVisibilityOff` (16), `IconInfo` (16), `IconRadar` (16), `IconPlay` (16), `IconCopy` (16), `IconDownload` (16), `IconRefresh` (16), `IconUpload` (18), `IconHourglass` (15), `IconCode` (20), `IconSearch` (20), `IconSettings` (20), `IconBrowser` (20), `IconClick` (20), `IconDevice` (20), `IconMegaphone` (20), `IconChart` (20), `IconFactCheck` (20), `IconShield` (18), `IconClock` (18), `IconSpark` (18), `IconCanvas` (18), `IconPlus` (18), `IconMinus` (18), `IconHistory` (18), `IconFit` (18), `IconTidy` (18), `IconMinimap` (18), `IconHome` (16), `IconClose` (18), `IconArrowUp` (16), `IconSliders` (18).
- **Theme Toggle SVGs (`ThemeToggle.tsx`):** `14×14`, `viewBox="0 0 24 24"`, `strokeWidth="2.2"`, `strokeLinecap="square"` (sun & crescent moon).
- **3D & Pixel Art SVGs (`shapeRendering="crispEdges"`, used on Landing):**
  - `Question3D`: `viewBox="0 0 156 176"` (amber/coral halftone `?`, rendered `clamp(104px,12vw,162px)`).
  - `Shield3D`: `viewBox="0 0 156 172"` (cyan/violet halftone shield + amber padlock, rendered `clamp(104px,12vw,162px)`).
  - `FaqClusterBL`: `viewBox="0 0 88 88"` (rendered `84×84px`).
  - `CoralCluster`: `viewBox="0 0 80 80"` (rendered `92×92px`).
  - `PixelClusterTopRight`: `viewBox="0 0 80 80"` (rendered `84×84px`).
  - `PixelClusterBottomLeft`: `viewBox="0 0 80 80"` (rendered `84×84px`).
  - `PixelBracket`: `viewBox="0 0 64 96"` (rendered `96×132px`).
  - *Unused SVG exports still present in `Icons.tsx`:* `StarburstCyan` (`144×112`), `LightningAmber` (`176×224`), `PixelEyeRadar` (`112×80`), `PixelBug` (`48×48`), `PixelArrow` (`112×128`), `PixelStar` (replaced by PNGs in `public/art/`).

---

## 6. Page-by-Page Visual Specifications

### 6.1 Landing Page (`/`)
- **Outer wrapper (`.page`):** `min-height: 100vh`, dot pattern `24×24px`.
- **Section 1 — Hero (`.heroOuter` → `.heroBlock`):**
  - `.heroOuter`: `max-width: 1480px`, `padding: 20px 24px 36px`.
  - `.heroBlock`: `background: var(--coral)`, `border: 2px solid var(--outline)`, `min-height: calc(100svh - 56px)`, `max-height: 820px`, `padding: 28px 44px 40px`, `shadow: 8px 8px 0 var(--shadow-color)`, `justify-content: space-between`.
  - `.navbar`: 3-column grid `auto 1fr auto`, `gap: 24px`. Wordmark box `38×38px` (`BrandMark size={26}`) + `UI / X GEMMA 4 LAB / AUTOPSY`. Center links `gap: 32px`. Right actions `gap: 10px` (sample link `h:40`, theme toggle `40×40`, CTA `h:40 px:20`).
  - `.heroCenter`: `max-width: 1120px`, `padding: 16px 0`. `.heroSubRow`: `max-width: 980px`, right-aligned, `padding-top: 8px`.
  - `.heroTagsWrap`: 2 rows (`4` + `3` pills), `gap: 10px`, `.tagPill` `padding: 12px 22px`.
  - Positioned art: starburst (`left: 18px; top: 72px`), bolt (`right: -6px; bottom: -60px`), pixelTR (`right: 26px; top: 96px`), pixelBL (`left: 10px; bottom: 165px`), bracketBL (`left: 88px; bottom: -2px`).
- **Marquee Ticker (`.tickerWrap`):** Full-width `--amber`, `border-y: 2px solid var(--outline)`, `padding: 11px 0`, `margin-bottom: 8px`, `gap: 32px`.
- **Sections 2, 3, 4 (`.section` → `.panel`):**
  - `.section`: `max-width: 1320px`, `padding: 58px 40px`.
  - `.panel`: `--surface-container-low`, `border: 2px solid var(--outline-variant)`, `shadow: 6px 6px 0 var(--shadow-color)`, `padding: 52px 56px`, `gap: 36px`.
  - `.sectionHeader`: centered, `max-width: 720px`, `gap: 14px`.
  - **Sec 2 (`#how-it-works`):** 3-col `.stepsGrid` (`gap: 28px`). Cards `padding: 20px 20px 24px`, `gap: 18px`, `16/9` banner image. `.tipBar`: `border: 1px solid var(--outline-variant)`, `padding: 16px 22px`, `gap: 18px`. Eye (`left:8px; top:2px`), Brain (`right:10px; top:122px`), CoralCluster (`left:56px; bottom:2px`).
  - **Sec 3 (`#verdicts`):** `.violetBlock` (`bg: var(--violet)`, `padding: 28px`), 4-col `.verdictsGrid` (`gap: 20px`). Cards `padding: 20px`, `gap: 14px`, icon box `44×44px`. Arrow (`left:-4px; top:4px`), Star (`right:4px; bottom:0`).
  - **Sec 4 (`#faq`):** 2-col `.faqGrid` (`gap: 22px`). Card top `padding: 16px 20px`, icon box `38×38px`, stamp `padding: 5px 10px`, body `padding: 18px 20px`, foot `padding: 10px 20px`. Below: `.stackRack` (`padding: 16px 20px`, `gap: 14px`) + 7 pills (`padding: 7px 10px`). Question3D (`left:0; top:6px`), Shield3D (`right:0; top:6px`), FaqClusterBL (`left:8px; bottom:24px`), BrainBR (`right:6px; bottom:12px`).
- **Footer (`.footerWrap` → `.ctaBar`):** `max-width: 1320px`, `padding: 12px 40px 48px`. `.ctaBar`: `padding: 32px 36px`, buttons `padding: 14px 22px` (secondary) and `14px 28px` (coral primary), `gap: 14px`. `.footerMeta`: `padding-top: 20px`, `12px`.

### 6.2 Offline Sample Report (`/sample`)
- **Top Bar (`.topBar`):** sticky `top: 0`, `height: 58px`, `padding: 0 20px`, `border-bottom: 2px solid var(--outline-variant)`. Brand `BrandMark size={22}` + `UIAUTOPSY` (`18px`) + amber `Sample report` stamp (`padding: 3px 9px`). Right buttons (`padding: 7px 12px`, `gap: 8px`).
- **Main Container (`.main`):** `max-width: 1240px`, `padding: 24px 20px 56px`, `gap: 20px`.
- **Notice Banner:** `--amber-tint`, `2px solid var(--amber)`, `padding: 12px 16px`, `shadow: 5px 5px 0 #090909`.
- **Hero Row:** 2-column grid `1.4fr 1fr`, `gap: 18px`. Summary card `padding: 20px`, snapshot card header `padding: 8px 12px`, img well `padding: 10px`.
- **Counts Grid:** `repeat(6, 1fr)`, `gap: 12px`, card `padding: 12px`, `border-bottom-width: 5px` (color-coded `--works`, `--broken`, `--amber`).
- **Toolbar:** filter pills `padding: 6px 11px` (`gap: 8px`) + `Copy fix prompt` amber button.
- **Result Cards Grid:** `repeat(2, 1fr)`, `gap: 16px`, card `padding: 14px`, `gap: 10px`. Before/After `shotsGrid`: `1fr 1fr`, `gap: 8px`, figure `padding: 5px`.
- **Lightbox:** fixed inset `0`, `rgba(10,10,10,0.9)`, inner `max-width: min(1160px, 95vw)`, `max-height: 92vh`, `border: 2px solid var(--amber)`, `padding: 10px`, image `max-height: 80vh`.

### 6.3 Audit Workspace (`/audit`)
- **Viewport Shell (`.workspace`):** `width: 100vw; height: 100dvh; overflow: hidden;` flex column.
- **Top Nav (`.topNav`):** `height: 58px`, `padding: 0 14px`, `border-bottom: 2px solid var(--outline-variant)`. URL input `width: min(420px, 100%)`, `min-width: 120px`.
- **Left Sidebar (`.sidebar`):** `width: 58px`, `padding: 12px 0`, `gap: 10px`, `border-right: 2px solid var(--outline-variant)`. Buttons `40×40px`. History badge `min-width: 17px; height: 17px; top: -5px; right: -5px`.
- **React Flow Canvas Configuration (`audit/page.tsx`):**
  - `minZoom={0.25}`, `maxZoom={2}`, `fitView`, `fitViewOptions={{ padding: 0.24, maxZoom: 0.92 }}`, `edges={[]}`, `snapToGrid={false}`.
  - **Setup Positions (`computeSetupPositions()`):**
    - `setup-target`: `{ x: 0, y: 110 }` (card width `310px` → `26px` horizontal gap to next)
    - `setup-design`: `{ x: 336, y: 110 }` (`310px` width)
    - `setup-scan`: `{ x: 672, y: 110 }` (`310px` width)
  - **Control Grid Positions (`computeGridPositions()`):**
    - `cols`: `<=4 → 2`, `<=9 → 3`, `<=16 → 4`, `<=20 → 5`, `>20 → 6`.
    - `startX`: `336` if snapshot present, else `0`. `startY`: `84`.
    - `colGap`: `300` (card `248px` → `52px` horizontal gap). `rowGap`: `290` (`DYNAMIC` card height ~`220–245px` `ESTIMATE`).
    - `page-snapshot`: `{ x: 0, y: 84 }` (card width `268px` → `68px` gap to col 0).
- **Floating Overlays:**
  - `.topOverlayBar`: `top: 12px; left: 14px; right: 14px;` (`right: 420px` when `DetailPanel` open).
  - `.controlsDock`: `left: 16px; bottom: 16px; padding: 5px; gap: 5px;`.
  - `.bottomDock`: `bottom: 16px; left: 50%; width: min(640px, calc(100% - 170px))` (panel open: `left: calc(50% - 178px); width: min(560px, calc(100% - 512px))`).
  - `.floatingBanner`: `bottom: 146px; left: 50%; max-width: min(660px, calc(100% - 28px))` (panel open: `left: calc(50% - 178px)`).
  - `.detailPanel`: `top: 12px; right: 14px; bottom: 14px; width: min(392px, calc(100% - 28px))`.
  - `.drawer` (History/Settings): `top: 14px; left: 14px; width: min(360px, calc(100% - 28px)); max-height: calc(100% - 28px)`.
  - `.scanLoaderCard`: `width: min(440px, 94vw); padding: 18px 20px`.
  - `.accessModalCard`: `width: min(520px, 95vw)`.

---

## 7. Known CSS Quirks & Inconsistencies to Preserve or Fix Intentionally
1. `.chatCountTag` references undefined `--font-mono` (falls back to system monospace).
2. Mobile `.mobileScroll` hard-codes dot color `#52524c` instead of `var(--dot-base)` (looks dark in Light mode).
3. `.sampleCardLink`, `.sampleInlineLink`, `.bannerLink`, `.linkTabBtn` use `var(--cyan)` / `var(--cyan-accent-text)` slightly inconsistently on hover vs resting.
4. `frontend/components/workspace/workspace.module.css` contains `.progressMiniWrap` / `.progressMiniTrack` / `.miniPreviewWrap` / `.miniPreviewImg` alongside newer `.progressStrip` and `.thumbStrip` (unused selector audit recommended).
5. `Icons.tsx` still exports unused pixel SVG components superseded by PNGs in `public/art/`.

---

## 8. Visual Reference Comparison Checklist

Use this QA checklist to verify UI visual fidelity against the product specification:

- [ ] **Global:** `0px` radius on every element, including buttons, inputs, modals, minimap, and focus rings.
- [ ] **Global:** Fonts loaded correctly (`Kanit` italic `800` for display headings; `Spline Sans Mono` `400`/`700` for UI/body).
- [ ] **Global:** Dark theme default `#181818` surface + `#f5f2eb` text; Light theme `#f4f0e6` surface + `#141412` text with zero FOUC on reload.
- [ ] **Global:** All 4 halftone `.dither-*` classes render crisp `8×8px` offset dots in both themes.
- [ ] **Global:** Status badges always show **Icon + Label + Color** (Works `#7cb5c8`, Broken `#d45d47`, Unclear `#e9b63b`, Not found `#2e2e2e`/`#e2dbca`).
- [ ] **Landing (`/`):** Amber `4px` scroll progress bar tracks top edge; hero stays within `max-height: 820px` inside `1480px` container.
- [ ] **Landing (`/`):** Coral hero includes corner registration marks, masked halftone dot bg, 3D starburst/bolt, `4+3` tag pills, and `28s` marquee ticker pausing on hover.
- [ ] **Landing (`/`):** `3`-col How It Works (`coral`/`amber`/`cyan`), `4`-col Violet Verdicts, `2`-col FAQ (`01`–`04` stamps), Tech Stack rack, CTA bar.
- [ ] **Landing (`/`):** Tactile keycap cards lift on hover (`-2/-3px, -3/-4px`); CTA buttons press down into `0` shadow on `:active`.
- [ ] **Sample (`/sample`):** Sticky `58px` top bar, amber `Sample report` stamp, `1.4fr 1fr` hero row, `6`-col count grid, `2`-col result cards, working `Escape` lightbox.
- [ ] **Workspace (`/audit`):** Fixed `100dvh` shell, `58px` top nav, `58px` left icon rail, viewport-locked cursor-lit `DotGridLayer` (`22px` gap).
- [ ] **Workspace (`/audit`):** Setup cards positioned horizontally (`0`, `336`, `672` × `y:110`, each `310px` wide); control cards `248px` wide at `300×290` grid spacing next to `268px` snapshot card.
- [ ] **Workspace (`/audit`):** Active testing card renders rotating conic-gradient `.testingOrbit` + pulsing amber shadow.
- [ ] **Workspace (`/audit`):** `DetailPanel` (`min(392px, ...)`), `BottomInputBar` (`min(640px, ...)`), and `topOverlayBar` shift cleanly when `DetailPanel` opens.
- [ ] **Workspace (`/audit`):** At `<= 768px`, canvas hides and `.mobileScroll` list appears; `DetailPanel` renders as `78dvh` bottom sheet; sidebar flips to `54px` bottom nav bar at `<= 900px`.

---

## 9. Related Documents
- [COMPONENT_VISUAL_SPECIFICATIONS.md](./COMPONENT_VISUAL_SPECIFICATIONS.md)
- [RESPONSIVE_DESIGN_SPECIFICATIONS.md](./RESPONSIVE_DESIGN_SPECIFICATIONS.md)
- [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md)
- [UI_COMPONENTS.md](./UI_COMPONENTS.md)
- [PAGE_SPECIFICATIONS.md](./PAGE_SPECIFICATIONS.md)
