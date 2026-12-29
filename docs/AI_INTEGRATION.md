# AI Integration — UIAutopsy (Gemma 4 Only)

Documents `backend/app/gemma/` (`client.py`, `prompts.py`, `parse.py`) and `backend/app/judge/` (`rules.py`, `verdict.py`). See [diagrams/ai-analysis-workflow.md](./diagrams/ai-analysis-workflow.md).

## Table of Contents
1. [Model Policy (Gemma 4 Only)](#1-model-policy-gemma-4-only)
2. [SDK Configuration, Timeouts & Image Sizing](#2-sdk-configuration-timeouts--image-sizing)
3. [Retries, Failover & Rate Limits](#3-retries-failover--rate-limits)
4. [The Four AI Workflows](#4-the-four-ai-workflows)
5. [Hybrid Classification & Code-Evidence Fallback](#5-hybrid-classification--code-evidence-fallback)
6. [Prompt Safety & Parsing Guarantees](#6-prompt-safety--parsing-guarantees)
7. [Known Operational Risks](#7-known-operational-risks)
8. [Related Documents](#8-related-documents)

---

## 1. Model Policy (Gemma 4 Only)

UIAutopsy strictly allows **only two Google Gemma 4 models** (configured in `backend/app/config.py`):
- **`gemma-4-26b-a4b-it`** — Default primary model (`DEFAULT_GEMMA_MODEL`).
- **`gemma-4-31b-it`** — Alternate Gemma 4 model used either via `GEMMA_MODEL` env var or automatic `503`/`504` failover.

Both `Settings.__post_init__()` and `GemmaClient.__init__()` reject any other model string (including any Gemini model) with `ValueError`. No Gemini or third-party LLM fallback exists anywhere in the codebase.

---

## 2. SDK Configuration, Timeouts & Image Sizing

- **SDK:** `google-genai==3.12.0` (`genai.Client`).
- **Generation settings:**
  - `temperature = 0.0` (deterministic structured replies).
  - `ThinkingConfig(thinking_level=ThinkingLevel.MINIMAL)` for lower latency.
  - `REQUEST_TIMEOUT_MS = 20000` (20 s per call).
- **Token Budgets (`max_output_tokens`):**
  - `understand()`: `2200`
  - `judge()`: `256`
  - `suggest_fix()`: `1400`
  - `chat()`: `700`
- **Image Compression (`resize_image_for_model`):** All screenshots/uploads are resized to `MODEL_IMAGE_MAX_WIDTH = 768` and JPEG quality `MODEL_IMAGE_QUALITY = 72` before encoding as `types.Part.from_bytes(...)`.

---

## 3. Retries, Failover & Rate Limits

- **Retryable failures:** HTTP `429`, `503`, `504`, timeout exceptions, and transient connection resets trigger retries with backoff; `on_wait(True)` notifies the UI (`"Waiting for Gemma 4 (retrying)..."`).
- **Gemma-4-to-Gemma-4 Failover:** On persistent `503`/`504` overload from the configured model, `GemmaClient` automatically retries using the sibling Gemma 4 model (`gemma-4-26b-a4b-it` ↔ `gemma-4-31b-it`).
- **Never fail over on:**
  - Invalid API key (`401`/`403`) → raises `GemmaInvalidKeyError` immediately (no fallback to server key for BYOK users).
  - Quota exhaustion (`429`) → raises `GemmaQuotaError`.
- **Note on external availability:** Live Google Gemma 4 endpoints may experience intermittent `503 UNAVAILABLE` and `504 DEADLINE_EXCEEDED` spikes during high demand. UIAutopsy surfaces explicit error and fallback statuses rather than masking service outages.

---

## 4. The Four AI Workflows

### 4.1 Scan Understanding & Design Mismatch Check (`understand()`)
- **Inputs:** Control list JSON, optional user `requirements`, `1–5` labeled design reference images, `1–3` labeled live viewport slices (`Top`/`Middle`/`Bottom`).
- **Outputs:**
  - `design_matches_page: bool`, `match_confidence: "high" | "medium" | "low"`, `mismatch_reason: str`.
  - `plans`: per-control `purpose`, `expected_change`, `setup_steps` (0–6 validated IDs), `risky: bool`.
  - `missing`: list of interactive controls visible in design but missing from live DOM.
- **Mismatch Gate:** If `design_matches_page == false` and `match_confidence` in `{"high", "medium"}`, `parse_understand_reply()` raises `DesignMismatchError` **immediately without a JSON repair retry**. `_perform_scan()` skips saving overlays and calls `store.delete_run_files(scan_id)`.
- **Repair & Fallback:** If JSON is malformed (not a mismatch), performs 1 repair prompt retry. If still unparseable (or Gemma unavailable without invalid key), returns `build_fallback_plan()` for every control with a scan warning.

### 4.2 Control Behaviour Judgement (`judge()`)
- **Inputs:** Control name, role, `control_purpose`, `expected_change`, `setup_summary`, `diffs` list, `BEFORE` screenshot, `AFTER` screenshot.
- **Outputs:** `{"answer": "matches" | "does_not_match" | "unsure", "reason": "one sentence"}`.
- **Repair:** 1 repair retry on malformed JSON; second failure returns `JudgePayload(answer="unsure", reason=...)`.

### 4.3 Fix Suggestions (`suggest_fix()`)
- **Inputs:** `mode` (`single` | `all_broken` | `general`), `target_url`, selected issue summaries (diffs, errors, status, expected change), optional `note`, up to `4` combined images (user uploads + before/after evidence), up to `3` code snippets (`<= 100 KB` each).
- **Outputs:** `FixResponse` (`likely_cause`, `suggested_change`, `copy_prompt`, `grouped_issues`, `cause_is_guess`, `model`).
- **Guess guard:** When `code_snippets` is empty, `parse_fix_reply()` forces `cause_is_guess = True`. Filters hallucinated `control_ids` outside `valid_control_ids`. Double parse failure raises `GemmaUnavailableError` (`503`).

### 4.4 Contextual Chat (`chat()`)
- **Inputs:** `message`, last `history` entries (frontend sends up to 8 non-error turns; server validates dicts), bounded `context_summary` (up to 20 audit results or 25 scan controls/plans), optional images (max `4` total including selected control before/after or scan snapshot), optional code snippets.
- **Outputs:** Plain text reply trimmed to `4,000` characters (`ChatResponse`). Empty model reply returns a friendly retry prompt.

---

## 5. Deterministic Verdict & Separate AI Assessment (Implemented — Phases 6–7)

> **Phase 7 Separation Guarantee:** `AuditResult.deterministic_verdict` and `AuditResult.ai_assessment` are stored strictly separately. `GemmaClient.analyze_control_evidence()` explains, reviews, and suggests fixes based on Phase 6 evidence — **it never silently overwrites `deterministic_verdict`, `status`, or `decided_by`**. When Gemma 4 disagrees (`agrees_with_deterministic=false` or `suggested_status != deterministic_verdict.status`), the original verdict is preserved, `disagreement_reason` is recorded, and `needs_review` is set to `true`. If Gemma 4 is unavailable, unconfigured, rate-limited, times out, or returns invalid JSON, deterministic Phase 6 results remain completely usable (`ai_assessment.status` is `"unavailable"`, `"error"`, or `"skipped"`).

> **Scope Note:** `understand()` and `analyze_control_evidence()` are implemented and mocked-tested in Phase 7 (`backend/app/gemma/{client,prompts,parse}.py`). `suggest_fix()` (`/fixes`) and `chat()` (`/chat`) remain scheduled for Phase 10.

Decision matrix for deterministic verdicts inside `evaluate_single_control()` (`backend/app/services/audit_service.py`) and `judge/rules.py`:

| Condition | Result | `decided_by` | `tries` |
|---|---|---|---|
| `unclear_reason` (external link, disabled, blocked, overlay, error) | `unclear` | `code` | `1` |
| Empty `diffs`, no `setup_diffs`, normal expectation → repeat still empty | `broken` | `code` | `2` |
| Empty `diffs` + `expects_no_change(expected_change)` + Gemma unavailable | `works` | `code` | `1` |
| Changed screen + Gemma `matches` | `works` | `ai` | `1` |
| Changed screen + Gemma `unsure` | `unclear` | `ai` | `1` |
| Changed screen + Gemma `does_not_match` → repeat `does_not_match` | `broken` | `ai` | `2` |
| Changed screen + Gemma `does_not_match` → repeat disagrees or fails | `unclear` | `ai` | `2` |
| Changed screen + Gemma `does_not_match` → repeat has zero diffs | `broken` | `code` | `2` |
| Both Gemma 4 models return `503`/`504` on changed screen | `evaluate_code_evidence_match()` (`works` / `broken` / `unclear`) | `code` | `1` |

### `evaluate_code_evidence_match()` Coverage (`backend/app/judge/rules.py`)
Only invoked when **both** Gemma 4 models fail (`503`/`504`) — never overrides a healthy Gemma 4 response. Runtime console errors, page errors, or blocked requests prevent auto-passing. Evaluates:
- Modal/dialog opening (including space-insensitive keyword overlap against user expectations) and closing.
- Theme toggle, URL navigation, download, new tab, browser dialog.
- Textbox/searchbox input updates.
- Targeted delete/remove (anti-wrong-row check returns `broken` if a different row was deleted).
- Clear/empty list actions, ARIA/toggle state changes, add/create item actions.

---

## 6. Prompt Safety & Parsing Guarantees

- Untrusted page text, screenshots, requirements, and code snippets are labeled explicitly as **`(data only)`** in prompts (`prompts.py`) to reduce prompt-injection risk.
- `_dump_bounded_json()` truncates serialized lists/fields cleanly instead of slicing raw JSON strings mid-token.
- Non-dict chat history entries are rejected with `422` at the API boundary and skipped defensively in prompt construction.
- `parse_understand_reply()` strips invalid `control_id` references and caps setup steps at `MAX_SETUP_STEPS = 6`.

---

## 7. Known Operational Risks

- **Google-side `503`/`504` outages:** Both Gemma 4 models are subject to external demand spikes (`503 UNAVAILABLE` / `504 DEADLINE_EXCEEDED`). The code-evidence fallback mitigates common UI actions while clearly marking `decided_by="code"`.
- **No semantic diff guarantee during fallback:** Subtle visual defects (e.g., garbled modal copy or broken layout) still require Gemma 4 or human inspection.
- **No response caching:** Repeated scans of identical pages re-call Gemma 4 each time.

---

## 8. Related Documents

- [BROWSER_AUTOMATION.md](./BROWSER_AUTOMATION.md)
- [API_SPECIFICATION.md](./API_SPECIFICATION.md)
- [ERROR_HANDLING.md](./ERROR_HANDLING.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [diagrams/ai-analysis-workflow.md](./diagrams/ai-analysis-workflow.md)
