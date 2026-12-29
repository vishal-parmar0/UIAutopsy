# Design Improvement Roadmap — UIAutopsy

> **Separation Notice:** All items below are **PROPOSED future enhancements**, not currently implemented.

## Table of Contents
1. [Existing Design Weaknesses](#1-existing-design-weaknesses)
2. [Accessibility Improvements](#2-accessibility-improvements)
3. [Mobile & Responsiveness Improvements](#3-mobile--responsiveness-improvements)
4. [UX & Workflow Enhancements](#4-ux--workflow-enhancements)
5. [Prioritized Summary Table](#5-prioritized-summary-table)
6. [Related Documents](#6-related-documents)

---

## 1. Existing Design Weaknesses

1. **Monolithic workspace files:** `frontend/app/audit/page.tsx` (`2,641` lines) and `workspace.module.css` (`2,824` lines) make visual iterations and responsive debugging risky.
2. **Stale sample report path text:** `/sample` still displays `/demo/broken` text even though the standalone demo moved to `demo/broken/index.html`.
3. **Text-only HTML export:** `ReportExport.ts` produces clean styled HTML but omits before/after screenshot proof (`data:` URIs or bundled assets).
4. **Desktop canvas density on 30-control batches:** Zooming out to fit 30 cards shrinks text and thumbnails; while mobile (`<= 768px`) already switches to a scrollable card list (`.mobileScroll`), desktop lacks a flat list/table view toggle for fast scanning.
5. **No explicit "Gemma degraded / fallback active" global banner:** Users only see `CODE` per card and a small note in `DetailPanel` when Google's Gemma 4 API returns `503`/`504`.
6. **Hardcoded `localhost` note in sample report:** Minor polish opportunity to clarify historical capture context.

---

## 2. Accessibility Improvements

- **Modal focus trapping & Escape handling:** Verify and add full keyboard focus trap + `Escape` close + focus restoration inside `AccessModal`, History/Settings drawers, and the `/audit` screenshot lightbox (currently `/sample` lightbox handles `Escape`).
- **Color-contrast audit on Light theme:** Run automated WCAG AA contrast checks across `--amber-accent-text`, `--cyan-accent-text`, disabled labels, and `dither-*` backgrounds.
- **Screen-reader canvas alternative:** Provide an accessible list/table view toggle alongside React Flow so keyboard/screen-reader users do not have to pan a spatial 2D canvas.
- **Live announcements:** Add `aria-live="polite"` summaries when audit counts change or a control finishes testing.

---

## 3. Mobile & Responsiveness Improvements

- **Verify rendered `390×844` mobile screenshots:** Responsive CSS rules (`.mobileScroll` card list at `<= 768px`, bottom nav bar at `<= 900px`, `78dvh` bottom-sheet `DetailPanel`) are implemented in `workspace.module.css`, though rendered device screenshots remain `UNVERIFIED`.
- **Light-mode mobile dot backdrop:** Update `.mobileScroll` from hard-coded `#52524c` to `var(--dot-base)` so dots adapt in Light theme.
- **Touch targets:** Audit sidebar/control-dock icon buttons to ensure `>= 44×44 px` tap areas on touch devices.

---

## 4. UX & Workflow Enhancements

- **Side-by-side before/after slider / diff highlight overlay:** Add an interactive drag slider or pixel-diff toggle inside the lightbox and `DetailPanel`.
- **Global health / Gemma status indicator:** Surface `busy`, `gemma_configured`, and temporary `503` fallback mode subtly in the workspace top nav.
- **Onboarding preset:** Offer a one-click "Try TaskBoard demo" hint (only when `ALLOW_LOCAL=true` or pointed at a hosted demo URL) without bundling the demo back into Next.js.
- **Inline character-count warning:** Highlight `expected_change` / `purpose` / `note` inputs as users approach character caps (`240`, `320`, `2000`).
- **Confirm before clearing History or overwriting edits:** Prevent accidental loss of unsaved `DetailPanel` drafts when switching cards.
- **Embed screenshots in HTML export:** Inline resized base64 thumbnails (with user opt-in checkbox to keep file size small).

---

## 5. Prioritized Summary Table

| Priority | Improvement | Impact | Effort |
|---|---|---|---|
| High | Verify `390×844` mobile rendering & fix Light-mode dot backdrop | Confirms `.mobileScroll` + bottom sheet behavior on phones | Low |
| High | Global "Gemma 4 overloaded → code-evidence fallback" banner | Prevents confusion during `503`/`504` spikes | Low |
| High | Modal focus trap + `Escape` + keyboard audit | WCAG usability compliance | Low |
| Medium | Flat table/list view toggle on `/audit` | Much easier scanning of 30-control batches | Medium |
| Medium | Screenshot-embedded HTML report export | Shareable self-contained proof | Medium |
| Medium | Before/after image diff slider in lightbox | Clearer visual proof | Low-Medium |
| Low | Update stale `/demo/broken` text in `sampleReport.json` & `/sample` | Eliminates confusion | Trivial |
| Low | Unsaved-draft guard when switching controls in `DetailPanel` | Prevents lost edits | Low |

---

## 6. Related Documents

- [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md)
- [UI_COMPONENTS.md](./UI_COMPONENTS.md)
- [PAGE_SPECIFICATIONS.md](./PAGE_SPECIFICATIONS.md)
- [WIREFRAME_SPECIFICATION.md](./WIREFRAME_SPECIFICATION.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
