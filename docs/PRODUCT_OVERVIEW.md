# Product Overview — UIAutopsy

## Table of Contents
1. [Introduction](#1-introduction)
2. [Core Value Proposition](#2-core-value-proposition)
3. [Key Features Summary](#3-key-features-summary)
4. [High-Level User Journey](#4-high-level-user-journey)
5. [Competitive Positioning](#5-competitive-positioning)
6. [Primary Use Cases](#6-primary-use-cases)
7. [Related Documents](#7-related-documents)

---

## 1. Introduction

**UIAutopsy** is a web-based diagnostic rig for auditing whether interactive UI controls on a live web application actually work as intended. Users submit a target URL alongside 1–5 design reference screenshots (PNG/JPEG), review the interactive controls discovered by real headless Chromium, execute audits in isolated browser contexts, and inspect visual and technical evidence powered by **Gemma 4**.

The repository also bundles a standalone **TaskBoard Demo** (`demo/`) containing:
- `demo/broken/index.html` — 4 planted button bugs.
- `demo/fixed/index.html` — working reference implementation.
- `demo/design.png` — reference mockup screenshot.

---

## 2. Core Value Proposition

| Typical Tooling Gap | How UIAutopsy Addresses It |
|---|---|
| Manual click-testing misses regressions or takes too long | Discovers up to 30 visible controls per batch and clicks each in a fresh Chromium context |
| DOM-only tests miss visual glitches | Captures before/after screenshots with numbered control outlines (`#id`) and sends them to Gemma 4 vision |
| LLM-only checks hallucinate "everything works" | Uses deterministic code checks for dead controls, repeats failures twice, and reports honest **"N of M tested controls passed"** counts |
| Black-box verdicts give no debugging clues | Attaches DOM/CSS/`localStorage`/dialog/download/network/console diffs, editable setup steps, AI fix prompts, and contextual chat |
| Visitors hesitate to share API keys or personal data | No database, 1-hour auto-wipe, secret/JWT redaction in storage diffs, RAM-only BYOK keys, and an offline `/sample` report |

---

## 3. Key Features Summary

- **Landing Experience (`/`)** — 3D Halftone editorial landing page explaining How It Works, Core Verdicts, FAQ & Guarantees, Tech Stack, and links to `/sample` and `/audit`.
- **Offline Sample Report (`/sample`)** — Pre-captured real TaskBoard audit (2 of 6 tested passed, 4 broken, 13 PNG screenshots) with filtering, lightbox zoom, and copyable fix prompt — zero API calls.
- **Interactive Canvas Workspace (`/audit`)** — Built on React Flow (`@xyflow/react`) with synchronized cursor-lit dot grid, zoom/fit/tidy/minimap controls, dark/light theme toggle, top URL bar, left navigation rail, bottom Gemma 4 chat dock, and right slide-over `DetailPanel`.
- **Scan & Mismatch Gate** — Multi-image upload (1–5 PNG/JPEG), vertical page band (`full`, `top`, `middle`, `bottom`), scrolled viewport slices (`Top`, `Middle`, `Bottom`, max 3), batch pagination (`batch_offset` stepping by 30 with out-of-range wrap-to-0 warning), and Gemma 4 startup design-vs-URL mismatch rejection.
- **Hybrid Audit Engine** — Fresh `BrowserContext` per click attempt, idle-noise subtraction (450 ms double capture), 0–6 configurable setup steps, live-filter `setup_diffs` handling, `expects_no_change()` detection, 2-try confirmation for dead controls and AI mismatches, automatic Gemma 4 failover (`26b` ↔ `31b`), and deterministic code-evidence fallback during Google `503`/`504` spikes.
- **Single-Control Re-audit & Cancel** — Edit any control's purpose, expected behavior, or setup steps and re-audit just that control, or cancel a running audit while preserving partial results.
- **AI Fix Plans & Chat** — Request grouped root-cause fix plans (`single`, `all_broken`, `general`) or ask contextual questions with optional image (max 2) and code file (max 3, 100 KB each) attachments.
- **Exports & Session History** — Download JSON, text-only HTML, or copy fix prompt; revisit up to 15 completed audit snapshots stored locally in `localStorage` for 1 hour.

---

## 4. High-Level User Journey

1. **Discover (`/`)** → Learn how UIAutopsy works or preview **`/sample`** immediately without keys.
2. **Configure (`/audit` — New screen)** → Paste URL, attach 1–5 design screenshots, add optional requirements, choose vertical band & batch offset, and enter Access Code or BYOK Gemma API key in `AccessModal`.
3. **Scan & Review** → Watch live async scan progress (`POST /scans`, polled every 600 ms). Review outlined page snapshots, discovered control cards, risky flags, and missing-from-design items. Optionally edit expectations/setup steps.
4. **Execute Audit** → Select controls (`All`, `Safe only`, individual checkboxes) and click **Start audit**. Watch live card updates (polled every 1.5 s) or cancel early if needed.
5. **Investigate & Fix** → Inspect before/after screenshots, DOM/error diffs, and verdict provenance (`AI` vs `CODE`). Re-audit tweaked controls, generate Fix Plans, chat with Gemma 4, or export reports.

See [USER_FLOWS.md](./USER_FLOWS.md) and [diagrams/user-journey.md](./diagrams/user-journey.md) for detailed flows.

---

## 5. Competitive Positioning

> [!NOTE]
> No formal external market benchmark exists in this repository; positioning below is conceptual based strictly on product capabilities.

- **Versus Playwright / Cypress test suites:** No test scripts required to discover and probe controls; weaker on deep multi-step business-logic assertions and CI determinism.
- **Versus visual-regression tools (e.g., Percy/Chromatic):** Tests *interactive behavior* after clicking controls, not just static rendering diffs; lacks cross-browser matrix and baseline history DB.
- **Versus generic AI UI reviewers:** Actually executes real Chromium clicks and captures runtime diffs rather than critiquing static screenshots alone.

---

## 6. Primary Use Cases

1. **Pre-demo sanity check** for hackathon or AI-generated web apps (`demo/broken/` style planted dead buttons).
2. **Design-fidelity check** comparing a Figma/PNG mockup against a live staging URL (with mismatch screening if the wrong screenshot is attached).
3. **Debugging ambiguous controls** using custom expected behavior + setup steps (e.g., type search query before clicking Search) and single-control re-audit.
4. **Generating ready-to-paste fix prompts** (with optional source code files attached) for coding assistants or engineering tickets.

---

## 7. Related Documents

- [PRD.md](./PRD.md)
- [FEATURE_SPECIFICATION.md](./FEATURE_SPECIFICATION.md)
- [USER_FLOWS.md](./USER_FLOWS.md)
- [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md)
- [AI_INTEGRATION.md](./AI_INTEGRATION.md)
