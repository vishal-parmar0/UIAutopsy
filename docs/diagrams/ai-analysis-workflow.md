# Diagram 05 — AI Analysis & Hybrid Verdict Workflow

Shows how `_evaluate_single_control()` in `backend/app/main.py`, `GemmaClient` in `backend/app/gemma/client.py`, and `judge/rules.py` / `judge/verdict.py` decide every control status strictly using **Gemma 4 models only** (`gemma-4-26b-a4b-it` and `gemma-4-31b-it`).

```mermaid
flowchart TD
    A["ControlRunEvidence from attempt 1"] --> B{"unclear_reason set (external link, disabled, blocked, overlay, error)?"}
    B -->|Yes| U1["Result: UNCLEAR (decided_by=code, tries=1)"]
    B -->|No| C{"Has before + after PNGs and ev.diffs is empty?"}

    C -->|Yes| D{"has_setup_diffs OR expects_no_change(expected_change)?"}
    D -->|No| E["Repeat test_control_once() in fresh BrowserContext"]
    E --> F{"Still no diffs?"}
    F -->|Yes| B1["Result: BROKEN (decided_by=code, tries=2)"]
    F -->|No| G["Proceed to Gemma 4 judge with attempt 2 evidence"]
    D -->|Yes| G

    C -->|No| G["Call GemmaClient.judge() (temperature=0.0, ThinkingLevel.MINIMAL, max 768px JPEG)"]
    G --> H{"Primary Gemma 4 model call"}
    H -->|200 OK| P["Parse strict JSON (1 repair retry if malformed)"]
    H -->|429/503/504/timeout| R["Retry with backoff"]
    R -->|Still 503/504| FO["Failover to alternate Gemma 4 model (26b <-> 31b)"]
    FO -->|200 OK| P
    FO -->|Both models 503/504| CE["evaluate_code_evidence_match() (rules.py)"]
    H -->|401/403| IK["Raise GemmaInvalidKeyError (no failover)"]

    CE -->|"works or broken"| CR["Result: WORKS/BROKEN (decided_by=code, tries=1)"]
    CE -->|"unclear (or no-diff expects_no_change -> works)"| CU["Result: UNCLEAR (decided_by=code, tries=1)"]

    P --> J1{"First Gemma answer"}
    J1 -->|matches| W1["Result: WORKS (decided_by=ai, tries=1)"]
    J1 -->|unsure| U2["Result: UNCLEAR (decided_by=ai, tries=1)"]
    J1 -->|does_not_match| REP["Repeat test_control_once() + GemmaClient.judge()"]
    REP --> J2{"Second answer"}
    J2 -->|does_not_match| B2["Result: BROKEN (decided_by=ai, tries=2)"]
    J2 -->|matches or unsure or unavailable| U3["Result: UNCLEAR (decided_by=ai, tries=2)"]
```
