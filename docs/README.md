# UIAutopsy Documentation Index

Complete, source-verified product and technical documentation for **UIAutopsy** (AI-powered live browser UI auditing platform powered by **Gemma 4**).

> **Documentation Scope:** Every technical claim is verified against the repository source code. Current implemented behavior is separated from proposed future enhancements. Unverified items are marked `UNVERIFIED` or `UNKNOWN`. No secrets or credentials are included.

---

## A. Product Documentation
| Document | Purpose |
|---|---|
| [PRD.md](./PRD.md) | Vision, problem statement, personas, goals/non-goals, FR/NFRs, user stories, acceptance criteria, scope, metrics |
| [PRODUCT_OVERVIEW.md](./PRODUCT_OVERVIEW.md) | Product introduction, value proposition, feature summary, competitive positioning, use cases |
| [FEATURE_SPECIFICATION.md](./FEATURE_SPECIFICATION.md) | Detailed specs, inputs/outputs, validation, errors, and acceptance criteria for every existing feature |
| [USER_FLOWS.md](./USER_FLOWS.md) | End-to-end journeys for `/`, `/sample`, `/audit`, mismatch screening, re-audit, AI assist, exports, history |

## B. Technical Architecture
| Document | Purpose |
|---|---|
| [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) | High-level frontend, backend, browser, AI, data flow, external integrations, security boundaries |
| [TECH_STACK.md](./TECH_STACK.md) | Pinned versions of Next.js, React, FastAPI, Playwright, `google-genai`, Gemma 4 models, Docker, CI |
| [DATABASE_DESIGN.md](./DATABASE_DESIGN.md) | Explicit in-memory + temp-disk persistence, entity model, TTL lifecycle, and *proposed* future DB schema |
| [API_SPECIFICATION.md](./API_SPECIFICATION.md) | Exact contract for all **11** existing FastAPI endpoints, headers, limits, schemas, errors, examples |
| [BROWSER_AUTOMATION.md](./BROWSER_AUTOMATION.md) | Playwright Chromium lifecycle, isolated contexts, SSRF interception, slices, state diffing, redaction |
| [AI_INTEGRATION.md](./AI_INTEGRATION.md) | Strict Gemma 4 policy (`26b`/`31b`), retries, failover, mismatch gate, code-evidence fallback, prompts |
| [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md) | URL/SSRF validation, auth & BYOK, HMAC ownership, upload hardening, risks & mitigations |

## C. UI/UX & Design Documentation
| Document | Purpose |
|---|---|
| [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md) | 3D Halftone Dark/Light hex tokens, fonts (`Kanit`, `Spline Sans Mono`), borders, status stamps, halftone CSS |
| [UI_COMPONENTS.md](./UI_COMPONENTS.md) | Inventory of all shared & workspace components, props, states, reusability |
| [PAGE_SPECIFICATIONS.md](./PAGE_SPECIFICATIONS.md) | Specifications for `/`, `/sample`, and `/audit` (setup, scan, review, running, report, drawers) |
| [WIREFRAME_SPECIFICATION.md](./WIREFRAME_SPECIFICATION.md) | Text-based desktop & mobile wireframes for every major screen |
| [VISUAL_REFERENCE.md](./VISUAL_REFERENCE.md) | Source-verified visual fidelity spec: colors, typography, textures, motion, assets, page layouts & comparison checklist |
| [COMPONENT_VISUAL_SPECIFICATIONS.md](./COMPONENT_VISUAL_SPECIFICATIONS.md) | Exact dimensions, spacing, borders, shadows, states & variants for every reusable UI component |
| [RESPONSIVE_DESIGN_SPECIFICATIONS.md](./RESPONSIVE_DESIGN_SPECIFICATIONS.md) | Every `@media` breakpoint and desktop/tablet/mobile rule across all stylesheets |
| [DESIGN_IMPROVEMENT_ROADMAP.md](./DESIGN_IMPROVEMENT_ROADMAP.md) | Weaknesses, accessibility, mobile, and UX enhancements (proposed only) |

## D. Engineering & Development Documentation
| Document | Purpose |
|---|---|
| [PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md) | Full folder tree, responsibilities, entry points, root generated files |
| [DEVELOPMENT_GUIDE.md](./DEVELOPMENT_GUIDE.md) | Prerequisites, env setup, backend/frontend/demo startup, gotchas |
| [TESTING_STRATEGY.md](./TESTING_STRATEGY.md) | All 14 pytest modules (`82` passing tests), CI checks, frontend gaps, acceptance test cases |
| [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md) | Docker/Playwright runtime, env matrix, hosting constraints, limitations |
| [ERROR_HANDLING.md](./ERROR_HANDLING.md) | Error envelope, HTTP mapping, browser & AI failure recovery, timeout reference |
| [KNOWN_ISSUES.md](./KNOWN_ISSUES.md) | Confirmed bugs, config drift (`TRUST_PROXY_HEADERS`), debt, external `503`/`504`, unverified areas |
| [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) | Phased engineering roadmap from Foundation to Post-MVP |
| [CHANGELOG.md](./CHANGELOG.md) | Evidence-based milestones only (no fabricated Git history/dates) |

## E. Project Management Documentation
| Document | Purpose |
|---|---|
| [REQUIREMENTS_TRACEABILITY.md](./REQUIREMENTS_TRACEABILITY.md) | Requirement-to-code/endpoint/test traceability matrix |
| [DEVELOPMENT_TASKS.md](./DEVELOPMENT_TASKS.md) | Epics and prioritized tasks with dependencies and acceptance criteria |
| [DECISION_LOG.md](./DECISION_LOG.md) | Verified existing ADRs vs proposed future ADRs |

## F. Architecture & Workflow Diagrams (`docs/diagrams/`)
1. [system-architecture.md](./diagrams/system-architecture.md) — High-level system architecture
2. [frontend-backend-communication.md](./diagrams/frontend-backend-communication.md) — API sequence diagram
3. [scan-workflow.md](./diagrams/scan-workflow.md) — Sync/async scanning & mismatch gate
4. [browser-automation-lifecycle.md](./diagrams/browser-automation-lifecycle.md) — Playwright browser & context lifecycle
5. [ai-analysis-workflow.md](./diagrams/ai-analysis-workflow.md) — Gemma 4 failover, judge & code-evidence fallback
6. [user-journey.md](./diagrams/user-journey.md) — End-to-end user journey across routes
7. [auth-and-authorization.md](./diagrams/auth-and-authorization.md) — Access code, BYOK, rate limits & HMAC ownership
8. [data-flow.md](./diagrams/data-flow.md) — Client RAM, `localStorage`, server memory & temp PNGs
9. [deployment-architecture.md](./diagrams/deployment-architecture.md) — CI & target production hosting topology
10. [component-relationships.md](./diagrams/component-relationships.md) — Frontend & backend module dependency map

---

## Suggested Reading Order
1. [PRD.md](./PRD.md) → [PRODUCT_OVERVIEW.md](./PRODUCT_OVERVIEW.md) → [FEATURE_SPECIFICATION.md](./FEATURE_SPECIFICATION.md)
2. [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) → [TECH_STACK.md](./TECH_STACK.md) → [DECISION_LOG.md](./DECISION_LOG.md)
3. [SECURITY_ARCHITECTURE.md](./SECURITY_ARCHITECTURE.md) → [DATABASE_DESIGN.md](./DATABASE_DESIGN.md) → [API_SPECIFICATION.md](./API_SPECIFICATION.md)
4. [BROWSER_AUTOMATION.md](./BROWSER_AUTOMATION.md) → [AI_INTEGRATION.md](./AI_INTEGRATION.md) → [ERROR_HANDLING.md](./ERROR_HANDLING.md)
5. [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md) → [VISUAL_REFERENCE.md](./VISUAL_REFERENCE.md) → [COMPONENT_VISUAL_SPECIFICATIONS.md](./COMPONENT_VISUAL_SPECIFICATIONS.md) → [RESPONSIVE_DESIGN_SPECIFICATIONS.md](./RESPONSIVE_DESIGN_SPECIFICATIONS.md) → [PAGE_SPECIFICATIONS.md](./PAGE_SPECIFICATIONS.md) → [UI_COMPONENTS.md](./UI_COMPONENTS.md) → [WIREFRAME_SPECIFICATION.md](./WIREFRAME_SPECIFICATION.md)
6. [KNOWN_ISSUES.md](./KNOWN_ISSUES.md) → [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) → [DEVELOPMENT_TASKS.md](./DEVELOPMENT_TASKS.md) → [TESTING_STRATEGY.md](./TESTING_STRATEGY.md)
