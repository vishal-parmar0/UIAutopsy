# UI Reference Assets Inventory — UIAutopsy

Complete inventory of all **27** visual image assets collected from the UIAutopsy repository. Original source files remain untouched in place. Every copy was verified byte-for-byte using SHA-256.

> **Exclusions:** `node_modules/`, `.next/`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `.env`, `.env.local`, credentials, and temporary runtime screenshots (`$TMPDIR/uiautopsy/`) were excluded. No new images were generated, altered, or renamed.

## Summary by Category

| Category Folder | Subfolder(s) | Asset Count | Notes |
|---|---|---:|---|
| `01-Branding/` | `logos/` (`2`), `favicon/` (`2`), `brand-assets/` (`0`) | **4** | Dark/Light brand logos + app icons |
| `02-Landing-Page/` | `illustrations/` (`9`), `screenshots/` (`0`), `backgrounds/` (`0`) | **9** | 6 floating 3D halftone PNGs + 3 mosaic JPG banners |
| `03-Dashboard/` | `screenshots/` (`0`), `components/` (`0`), `backgrounds/` (`0`) | **0** | Built with React Flow, CSS Modules, and inline SVGs |
| `04-Audit-Interface/` | `screenshots/` (`0`), `browser-views/` (`0`), `interaction-states/` (`0`) | **0** | No static screenshots committed in repository |
| `05-Reports/` | `screenshots/` (`13`), `charts/` (`0`), `report-visuals/` (`0`) | **13** | Saved TaskBoard broken-demo audit captures rendered on `/sample` |
| `06-Sample-Demo/` | root `design.png` (`1`), `broken-version/` (`0`), `fixed-version/` (`0`) | **1** | Shared TaskBoard reference mockup; HTML demos have no bundled screenshots |
| `07-Other-UI-Assets/` | — | **0** | No uncategorized raster UI files |
| **Total** | | **27** | **0** duplicate filenames · **0** hash mismatches |

---

## Collected Asset Inventory

### `01-Branding/` (`4` assets)

| Filename | New Location | Original Source | Format | Dimensions / Mode | Size | Type | UI Purpose |
|---|---|---|---|---|---:|---|---|
| `logo-dark.png` | `01-Branding/logos/logo-dark.png` | `frontend/public/logo-dark.png` | PNG | `256 × 256` RGBA | 8,045 B | Logo | `BrandMark` icon displayed in Dark theme across `/`, `/sample`, and `/audit` |
| `logo-light.png` | `01-Branding/logos/logo-light.png` | `frontend/public/logo-light.png` | PNG | `256 × 256` RGBA | 8,134 B | Logo | `BrandMark` icon displayed in Light theme across `/`, `/sample`, and `/audit` |
| `icon.png` | `01-Branding/favicon/icon.png` | `frontend/app/icon.png` | PNG | `192 × 192` RGBA | 23,002 B | Icon / Favicon | Next.js web app favicon |
| `apple-icon.png` | `01-Branding/favicon/apple-icon.png` | `frontend/app/apple-icon.png` | PNG | `180 × 180` RGB | 6,010 B | Icon / Favicon | iOS / Apple touch home-screen icon |

### `02-Landing-Page/illustrations/` (`9` assets)

| Filename | New Location | Original Source | Format | Dimensions / Mode | Size | Type | UI Purpose |
|---|---|---|---|---|---:|---|---|
| `starburst-3d.png` | `02-Landing-Page/illustrations/starburst-3d.png` | `frontend/public/art/starburst-3d.png` | PNG | `560 × 530` RGBA | 355,955 B | Illustration | Hero left floating 3D cyan halftone starburst (`/` section 1) |
| `bolt-3d.png` | `02-Landing-Page/illustrations/bolt-3d.png` | `frontend/public/art/bolt-3d.png` | PNG | `357 × 560` RGBA | 254,343 B | Illustration | Hero bottom-right floating 3D amber lightning bolt (`/` section 1) |
| `eye-3d.png` | `02-Landing-Page/illustrations/eye-3d.png` | `frontend/public/art/eye-3d.png` | PNG | `537 × 560` RGBA | 511,626 B | Illustration | Floating 3D eye graphic in *How It Works* (`/` section 2, top-left, rotated `-16deg`) |
| `brain-3d.png` | `02-Landing-Page/illustrations/brain-3d.png` | `frontend/public/art/brain-3d.png` | PNG | `560 × 494` RGBA | 457,104 B | Illustration | Floating 3D brain graphic reused in *How It Works* (right) and *FAQ* (bottom-right, rotated `8deg`) |
| `arrow-3d.png` | `02-Landing-Page/illustrations/arrow-3d.png` | `frontend/public/art/arrow-3d.png` | PNG | `560 × 522` RGBA | 353,445 B | Illustration | Floating 3D arrow graphic in *Core Verdicts* (`/` section 3, top-left) |
| `star-3d.png` | `02-Landing-Page/illustrations/star-3d.png` | `frontend/public/art/star-3d.png` | PNG | `560 × 559` RGBA | 306,471 B | Illustration | Floating 3D star graphic in *Core Verdicts* (`/` section 3, bottom-right) |
| `banner-coral.jpg` | `02-Landing-Page/illustrations/banner-coral.jpg` | `frontend/public/art/banner-coral.jpg` | JPEG | `900 × 506` RGB | 70,065 B | Illustration | *Show the screen* step-card pixel mosaic banner (`16:9` crop) |
| `banner-amber.jpg` | `02-Landing-Page/illustrations/banner-amber.jpg` | `frontend/public/art/banner-amber.jpg` | JPEG | `900 × 506` RGB | 103,466 B | Illustration | *Click every control* step-card pixel mosaic banner (`16:9` crop) |
| `banner-cyan.jpg` | `02-Landing-Page/illustrations/banner-cyan.jpg` | `frontend/public/art/banner-cyan.jpg` | JPEG | `900 × 506` RGB | 87,059 B | Illustration | *Prove the verdict* step-card pixel mosaic banner (`16:9` crop) |

### `05-Reports/screenshots/` (`13` assets)

Real saved captures from a TaskBoard broken-demo audit (`capturedAt: 2026-12-28`, `frontend/lib/sampleReport.json`), displayed offline on `/sample`.

| Filename | New Location | Original Source | Format | Dimensions / Mode | Size | Type | UI Purpose |
|---|---|---|---|---|---:|---|---|
| `snapshot.png` | `05-Reports/screenshots/snapshot.png` | `frontend/public/sample/snapshot.png` | PNG | `1280 × 720` RGB | 47,212 B | Actual Screenshot | Captured TaskBoard broken-demo page with numbered control outlines (`16` controls) |
| `ctrl-1-before.png` | `05-Reports/screenshots/ctrl-1-before.png` | `frontend/public/sample/ctrl-1-before.png` | PNG | `1280 × 720` RGB | 44,768 B | Actual Screenshot | Control `#01 Toggle dark mode` — BEFORE click (Broken) |
| `ctrl-1-after.png` | `05-Reports/screenshots/ctrl-1-after.png` | `frontend/public/sample/ctrl-1-after.png` | PNG | `1280 × 720` RGB | 45,125 B | Actual Screenshot | Control `#01 Toggle dark mode` — AFTER click (Broken, no change) |
| `ctrl-2-before.png` | `05-Reports/screenshots/ctrl-2-before.png` | `frontend/public/sample/ctrl-2-before.png` | PNG | `1280 × 720` RGB | 44,877 B | Actual Screenshot | Control `#02 About` — BEFORE click (Works) |
| `ctrl-2-after.png` | `05-Reports/screenshots/ctrl-2-after.png` | `frontend/public/sample/ctrl-2-after.png` | PNG | `1280 × 720` RGB | 61,909 B | Actual Screenshot | Control `#02 About` — AFTER click (Works, modal opened) |
| `ctrl-4-before.png` | `05-Reports/screenshots/ctrl-4-before.png` | `frontend/public/sample/ctrl-4-before.png` | PNG | `1280 × 720` RGB | 44,714 B | Actual Screenshot | Control `#04 Add task` — BEFORE click (Broken) |
| `ctrl-4-after.png` | `05-Reports/screenshots/ctrl-4-after.png` | `frontend/public/sample/ctrl-4-after.png` | PNG | `1280 × 720` RGB | 44,769 B | Actual Screenshot | Control `#04 Add task` — AFTER click (Broken, no change) |
| `ctrl-6-before.png` | `05-Reports/screenshots/ctrl-6-before.png` | `frontend/public/sample/ctrl-6-before.png` | PNG | `1280 × 720` RGB | 44,818 B | Actual Screenshot | Control `#06 Search` — BEFORE click (Broken) |
| `ctrl-6-after.png` | `05-Reports/screenshots/ctrl-6-after.png` | `frontend/public/sample/ctrl-6-after.png` | PNG | `1280 × 720` RGB | 44,887 B | Actual Screenshot | Control `#06 Search` — AFTER click (Broken, no change) |
| `ctrl-10-before.png` | `05-Reports/screenshots/ctrl-10-before.png` | `frontend/public/sample/ctrl-10-before.png` | PNG | `1280 × 720` RGB | 44,873 B | Actual Screenshot | Control `#10 Clear completed` — BEFORE click (Broken) |
| `ctrl-10-after.png` | `05-Reports/screenshots/ctrl-10-after.png` | `frontend/public/sample/ctrl-10-after.png` | PNG | `1280 × 720` RGB | 45,709 B | Actual Screenshot | Control `#10 Clear completed` — AFTER click (Broken, no change) |
| `ctrl-12-before.png` | `05-Reports/screenshots/ctrl-12-before.png` | `frontend/public/sample/ctrl-12-before.png` | PNG | `1280 × 720` RGB | 44,946 B | Actual Screenshot | Control `#12 Delete Review design mockup` — BEFORE click (Works) |
| `ctrl-12-after.png` | `05-Reports/screenshots/ctrl-12-after.png` | `frontend/public/sample/ctrl-12-after.png` | PNG | `1280 × 720` RGB | 39,069 B | Actual Screenshot | Control `#12 Delete Review design mockup` — AFTER click (Works, task removed) |

### `06-Sample-Demo/` (`1` asset)

| Filename | New Location | Original Source | Format | Dimensions / Mode | Size | Type | UI Purpose |
|---|---|---|---|---|---:|---|---|
| `design.png` | `06-Sample-Demo/design.png` | `demo/design.png` | PNG | `1280 × 720` RGB | 43,333 B | Design Mockup / Reference | Shared TaskBoard reference screenshot used when auditing both `demo/broken/index.html` and `demo/fixed/index.html`; also displayed on `demo/index.html` |

---

## Code-Defined Visual Assets (Not Standalone Image Files)

These visual elements exist directly in source code rather than as image files:

- **Inline SVG Icons & Decorative Halftone Pixel Art (`frontend/components/Icons.tsx`):** `35` UI stroke/fill icons (`viewBox="0 0 24 24"`) plus decorative crisp-edge SVG illustrations (`Question3D`, `Shield3D`, `FaqClusterBL`, `CoralCluster`, `PixelClusterTopRight`, `PixelClusterBottomLeft`, `PixelBracket`, and unused legacy exports `StarburstCyan`, `LightningAmber`, `PixelEyeRadar`, `PixelBug`, `PixelArrow`, `PixelStar`).
- **Theme Toggle Icons (`frontend/components/ThemeToggle.tsx`):** Inline `14×14` sun and crescent moon SVGs.
- **CSS Dot & Halftone Backgrounds:** Pure CSS `radial-gradient(...)` patterns in `frontend/app/globals.css` (`.dither-coral`, `.dither-amber`, `.dither-cyan`, `.dither-violet`), `frontend/app/landing.module.css` (`.page`, `.heroHalftoneBg`, `.heroCorners`), and `frontend/components/workspace/workspace.module.css` (`.dotLayerBase`, `.dotLayerLit`, `.mobileScroll`).
- **Typography Assets:** `Kanit` (`800` normal/italic) and `Spline Sans Mono` (`400`, `700`) loaded dynamically via `next/font/google` in `frontend/app/layout.tsx` (no local `.woff`/`.ttf` files exist in the repo).

---

## Missing or Unavailable UI References

- **Landing page full-page screenshots (`02-Landing-Page/screenshots/`):** None stored in the repository (Dark/Light desktop and mobile).
- **Dashboard / Workspace component screenshots (`03-Dashboard/`):** None stored in the repository.
- **Audit Interface screenshots (`04-Audit-Interface/`):** None stored in the repository. Runtime audit captures are stored transiently in `$TMPDIR/uiautopsy/` and auto-deleted after `1` hour.
  - *Note:* Two earlier conversation screenshots exist outside the project root under the user's Antigravity attachment cache; they were intentionally **not** copied because they lie outside the repository and include personal browser UI (tabs/bookmarks).
- **Charts / Report visuals (`05-Reports/charts/`, `05-Reports/report-visuals/`):** Not applicable — UIAutopsy renders numeric verdict count cards and before/after PNGs rather than raster charts.
- **Fixed TaskBoard demo screenshots (`06-Sample-Demo/fixed-version/`):** None stored in the repository; `demo/fixed/index.html` is a standalone HTML page.
- **Broken TaskBoard demo standalone app (`06-Sample-Demo/broken-version/`):** `demo/broken/index.html` is HTML/CSS/JS; its captured audit screenshots are cataloged in `05-Reports/screenshots/` above to avoid duplicate copies.
- **Design source files (`.fig`, `.sketch`, `.psd`):** None exist in the repository.

---

## Related Documentation
- [VISUAL_REFERENCE.md](../docs/VISUAL_REFERENCE.md)
- [COMPONENT_VISUAL_SPECIFICATIONS.md](../docs/COMPONENT_VISUAL_SPECIFICATIONS.md)
- [RESPONSIVE_DESIGN_SPECIFICATIONS.md](../docs/RESPONSIVE_DESIGN_SPECIFICATIONS.md)
- [DESIGN_SYSTEM.md](../docs/DESIGN_SYSTEM.md)
