# Development Tasks & Epics — UIAutopsy

Actionable engineering backlog for hardening, modularizing, and extending UIAutopsy. Aligned with [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md).

## Table of Contents
1. [Epic 1: Repository, Config & Tooling](#epic-1-repository-config--tooling)
2. [Epic 2: Security, Ownership & Ephemeral Storage](#epic-2-security-ownership--ephemeral-storage)
3. [Epic 3: Browser Automation Engine](#epic-3-browser-automation-engine)
4. [Epic 4: Gemma 4 Client & Hybrid Judge](#epic-4-gemma-4-client--hybrid-judge)
5. [Epic 5: FastAPI Routes & Concurrency](#epic-5-fastapi-routes--concurrency)
6. [Epic 6: Frontend Foundation, Landing & Sample](#epic-6-frontend-foundation-landing--sample)
7. [Epic 7: Modular Audit Workspace](#epic-7-modular-audit-workspace)
8. [Epic 8: Testing, Accessibility & Deployment](#epic-8-testing-accessibility--deployment)
9. [Related Documents](#9-related-documents)

---

## Epic 1: Repository, Config & Tooling
| Task ID | Task | Priority | Deps | Acceptance Criteria |
|---|---|---|---|---|
| E1-T1 | Scaffold clean monorepo (`backend/`, `frontend/`, `demo/`) with `.gitignore` & accurate `.env.example` | P0 | None | No secret files tracked; `.env.example` only lists implemented variables |
| E1-T2 | Align Python `3.12`, Node `22`, Dockerfile Playwright tag == `requirements.txt`, and CI workflow | P0 | E1-T1 | CI builds cleanly and runs tests on PR/push |
| E1-T3 | Add ESLint, Prettier, Ruff, and Mypy configs | P2 | E1-T1 | Lint/format/type checks pass with zero errors |

## Epic 2: Security, Ownership & Ephemeral Storage
| Task ID | Task | Priority | Deps | Acceptance Criteria |
|---|---|---|---|---|
| E2-T1 | Implement `validate_url()` SSRF/DNS/metadata/CGNAT guard + investigate DNS pinning / egress firewall | P0 | E1-T1 | All unsafe URLs/private IPs/metadata hosts blocked; `ALLOW_LOCAL` defaults `false` |
| E2-T2 | Implement `check_access_password`, `compute_owner_hash`, fail-closed `check_owner_hash()` | P0 | E1-T1 | Empty `expected_hash` returns `False`; cross-owner requests return `403 owner_mismatch` |
| E2-T3 | Implement `RateLimiter` with opt-in `TRUST_PROXY_HEADERS` support | P1 | E1-T1 | Verified per-client IP extraction behind trusted proxy and direct IP fallback when `false` |
| E2-T4 | Implement `MemoryStore` (no raw image bytes kept in RAM post-write; background TTL sweep) | P1 | E2-T2 | Temp PNGs expire cleanly after 1 h; zero path traversal; RAM stays bounded |

## Epic 3: Browser Automation Engine
| Task ID | Task | Priority | Deps | Acceptance Criteria |
|---|---|---|---|---|
| E3-T1 | Singleton `BrowserManager` with isolated `BrowserContext`, `service_workers="block"`, SSRF route guard | P0 | E2-T1 | Context always closed in `finally`; redirected private requests aborted |
| E3-T2 | Implement `COLLECT_CONTROLS_JS`, slice capture (`Top`/`Middle`/`Bottom`), batch pagination & offset wrap | P0 | E3-T1 | Max 30 controls/batch; out-of-range offset wraps to `0` with warning |
| E3-T3 | Implement `CAPTURE_STATE_JS`, idle-noise subtraction, secret/JWT redaction, Pillow `#id` outlines | P0 | E3-T1 | Secrets redacted as `[redacted]`; duplicate labels have unique keys |
| E3-T4 | Implement `test_control_once()` with setup steps (`0–6`), `setup_diffs` filtering, external link guard | P0 | E3-T3 | Dead buttons yield `[]` diffs; live-filter typing diffs surface in `setup_diffs` |

## Epic 4: Gemma 4 Client & Hybrid Judge
| Task ID | Task | Priority | Deps | Acceptance Criteria |
|---|---|---|---|---|
| E4-T1 | Enforce `ALLOWED_GEMMA_MODELS = ("gemma-4-26b-a4b-it", "gemma-4-31b-it")` | P0 | E1-T1 | Non-Gemma-4 models raise `ValueError` |
| E4-T2 | Implement `GemmaClient` with `ThinkingLevel.MINIMAL`, 768px JPEG resize, `429`/`503`/`504` retries, `26b` ↔ `31b` failover | P0 | E4-T1 | Never fails over on `401`/`403` or `429` |
| E4-T3 | Implement prompts (`_dump_bounded_json`, `(data only)`) & `parse.py` (`DesignMismatchError`) | P0 | E4-T1 | High/medium mismatch skips repair retry and aborts scan |
| E4-T4 | Implement `judge/rules.py` (`expects_no_change`, `evaluate_code_evidence_match`) & `judge/verdict.py` | P0 | E4-T3 | Anti-wrong-row check passes; runtime errors block auto-pass; repeat rule verified |

## Epic 5: FastAPI Routes & Concurrency
| Task ID | Task | Priority | Deps | Acceptance Criteria |
|---|---|---|---|---|
| E5-T1 | Split routes into routers (`health`, `scans`, `audits`, `assist`) implementing all 11 documented endpoints | P0 | E2–E4 | Matches `API_SPECIFICATION.md` schemas and error codes verbatim |
| E5-T2 | Apply concurrency slot/semaphore across `/scan`, `/scans`, `/audits`, and `/retest` | P1 | E5-T1 | Concurrent scan/audit storms return `503 busy` cleanly instead of OOM |
| E5-T3 | Add security response headers (`CSP`, `nosniff`, `Referrer-Policy`) + server-side BYOK HTTPS check | P1 | E5-T1 | Headers present on responses; plain-HTTP non-local BYOK rejected |

## Epic 6: Frontend Foundation, Landing & Sample
| Task ID | Task | Priority | Deps | Acceptance Criteria |
|---|---|---|---|---|
| E6-T1 | Implement 3D Halftone CSS tokens (`globals.css`), fonts, `ThemeToggle`, `Icons`, `LandingMotion`, `LoadingDots` | P0 | E1-T1 | Zero FOUC on theme load; `prefers-reduced-motion` honored |
| E6-T2 | Build `/` landing page & `/sample` offline report (fix `/demo/broken` drift) | P0 | E6-T1 | `/sample` makes 0 API calls; lightbox closes on `Escape` |
| E6-T3 | Implement typed `lib/api.ts`, `lib/types.ts`, and `ReportExport.ts` (+ optional embedded screenshots in HTML export) | P1 | E5-T1 | Zero unused exports; optional base64 thumbnail toggle works |

## Epic 7: Modular Audit Workspace
| Task ID | Task | Priority | Deps | Acceptance Criteria |
|---|---|---|---|---|
| E7-T1 | Decompose `/audit` into hooks + focused drawers/panels (each file `< 400` lines) | P1 | E6-T3 | Clean separation of scan/audit polling, history, canvas layout, and UI |
| E7-T2 | Implement React Flow canvas, `DotGridLayer`, `CanvasControls`, `AuditSetupNodes`, `ControlCardNode`, `DetailPanel` | P0 | E7-T1 | Smooth pan/zoom, live card updates, editable purpose/expected/setup steps |
| E7-T3 | Implement `BottomInputBar`, `AccessModal`, `AuthImage`, global "Gemma fallback active" banner, list/table view toggle | P1 | E7-T2 | Accessible non-canvas view works on desktop & mobile |

## Epic 8: Testing, Accessibility & Deployment
| Task ID | Task | Priority | Deps | Acceptance Criteria |
|---|---|---|---|---|
| E8-T1 | Expand backend pytest suite (covering `TRUST_PROXY_HEADERS`, scan slot, fail-closed `owner_hash`) | P0 | E5-T2 | All pytest tests green in CI |
| E8-T2 | Add Vitest component tests + Playwright UI E2E tests against mocked API & standalone `demo/` | P1 | E7-T3 | Core user flows tested automatically |
| E8-T3 | Accessibility audit: modal focus trap, `Escape`, WCAG AA contrast in Dark & Light themes | P1 | E7-T3 | Zero critical axe violations |
| E8-T4 | Verify `390×844` mobile screenshots, container RAM usage, and live Render/Vercel deployment (`?probe=true`) | P1 | E8-T1 | Health probe green over HTTPS |

## Related Documents
- [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md)
- [REQUIREMENTS_TRACEABILITY.md](./REQUIREMENTS_TRACEABILITY.md)
- [TESTING_STRATEGY.md](./TESTING_STRATEGY.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
