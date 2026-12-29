"""Deterministic, explainable classification rules for control interactions (Phase 6)."""

from __future__ import annotations

import re
from typing import Any

from app.models import Control, DeterministicVerdict, Plan

_NO_CHANGE_RE = re.compile(
    r"(?i)\b(no change|does nothing|stays? (the )?same|remains? unchanged|no visible change|already active|disabled)\b"
)
_DESTRUCTIVE_RE = re.compile(
    r"(?i)\b(delete account|remove account|close account|deactivate account|"
    r"pay now|make payment|confirm payment|submit payment|checkout|purchase|place order|"
    r"buy now|charge card|transfer funds|wire transfer|unsubscribe all|"
    r"drop database|reset all data|wipe data)\b"
)
_ACTIONABLE_NON_IDEMPOTENT_ROLES = frozenset({"button", "checkbox", "radio", "switch", "combobox", "tab"})


def is_destructive_or_payment_label(name: str, role: str = "") -> bool:
    """Block clearly irreversible account, purchase, or payment interactions."""
    combined = f"{name} {role}".strip()
    return bool(_DESTRUCTIVE_RE.search(combined))


def expects_no_change(expected_change: str) -> bool:
    """Detect user/plan expectations that legitimately predict zero visual change."""
    return bool(expected_change and _NO_CHANGE_RE.search(expected_change))


def build_fallback_plan(control: Control) -> Plan:
    """Create a deterministic safe plan when Gemma 4 planning is unavailable or skipped."""
    risky = is_destructive_or_payment_label(control.name, control.role)
    if control.role == "link":
        purpose = f"Navigate via link '{control.name}'"
        expected = "Navigates to the intended same-origin destination or updates URL."
    elif control.role in {"checkbox", "radio", "switch"}:
        purpose = f"Toggle {control.role} '{control.name}'"
        expected = f"Updates the {control.role} checked/selected state."
    elif control.role == "combobox" or control.tag == "select":
        purpose = f"Select an option in '{control.name}'"
        expected = "Updates the selected option value."
    elif control.role in {"textbox", "searchbox"} or control.tag in {"input", "textarea"}:
        purpose = f"Enter text in '{control.name}'"
        expected = "Updates the input value and any live validation or search feedback."
    else:
        purpose = f"Activate {control.role} '{control.name}'"
        expected = "Produces an observable UI, DOM, style, modal, or navigation change."

    return Plan(
        control_id=control.id,
        purpose=purpose[:240],
        expected_change=expected[:320],
        setup_steps=[],
        risky=risky,
    )


def evaluate_code_evidence_match(
    control_name: str,
    control_role: str,
    expected_change: str,
    diffs: list[str],
    *,
    console_errors: list[str] | None = None,
    page_errors: list[str] | None = None,
    blocked_request: bool = False,
) -> DeterministicVerdict:
    """Evaluate strong deterministic evidence rules (also safe fallback when AI is unavailable)."""
    c_errors = console_errors or []
    p_errors = page_errors or []
    if c_errors or p_errors:
        all_errs = [*c_errors, *p_errors]
        return DeterministicVerdict(
            status="broken",
            reason=f"Runtime error detected after interacting with '{control_name}': {all_errs[0][:140]}",
            evidence=all_errs[:5],
            confidence="high",
            limitations=["Error captured in browser console/pageerror; root cause requires code inspection."],
        )
    if blocked_request:
        return DeterministicVerdict(
            status="unclear",
            reason="An outgoing request triggered by the control was blocked by SSRF security policy.",
            evidence=["blocked_request=true"],
            confidence="medium",
            limitations=["Blocked destinations are never contacted during audits."],
        )

    joined = " | ".join(diffs).lower()
    expected_lower = (expected_change or "").lower()
    name_lower = (control_name or "").lower()

    # Targeted delete anti-wrong-row check:
    # if user clicked "Delete <target>" and a different item row was removed, flag broken!
    if "delete " in name_lower and "removed item:" in joined:
        target = name_lower.split("delete ", 1)[1].strip()
        removed_lines = [d.lower() for d in diffs if d.lower().startswith("removed item:")]
        if removed_lines and not any(target in line for line in removed_lines):
            return DeterministicVerdict(
                status="broken",
                reason=f"Deleting '{control_name}' removed a different row instead of '{target}'.",
                evidence=diffs[:6],
                confidence="high",
                limitations=[],
            )

    if any(
        marker in joined
        for marker in (
            "url changed:",
            "dialog opened:",
            "dialog closed",
            "download triggered:",
            "new tab opened:",
            "browser dialog:",
            "theme/style ",
            "checked changed:",
            "aria_checked changed:",
            "aria_pressed changed:",
            "aria_expanded changed:",
            "aria_selected changed:",
            "list item count changed:",
            "removed item:",
            "added item:",
            "status/feedback updated:",
            "validation invalid count changed:",
        )
    ):
        if expects_no_change(expected_lower):
            return DeterministicVerdict(
                status="unclear",
                reason="Observable UI state changed even though no change was expected.",
                evidence=diffs[:6],
                confidence="low",
                limitations=["Verify manually whether this change is intentional."],
            )
        return DeterministicVerdict(
            status="works",
            reason=f"Observable state change verified after interacting with '{control_name}': {diffs[0][:140]}",
            evidence=diffs[:8],
            confidence="high",
            limitations=["Deterministic code checks confirm state changed; visual aesthetics require AI or human review."],
        )

    if diffs:
        return DeterministicVerdict(
            status="works",
            reason=f"Interaction produced observable DOM/state updates ({len(diffs)} diff item(s)).",
            evidence=diffs[:8],
            confidence="medium",
            limitations=["Semantic match to visual mockup requires AI or human review."],
        )

    return DeterministicVerdict(
        status="unclear",
        reason="No reliable observable DOM or browser event evidence was detected.",
        evidence=[],
        confidence="low",
        limitations=["May trigger backend-only, canvas, audio, or external effects."],
    )


def classify_deterministic_evidence(
    evidence: dict[str, Any],
    *,
    expected_change: str = "",
) -> DeterministicVerdict:
    """Classify a single control's raw interaction evidence deterministically."""
    name = str(evidence.get("control_name") or "control")
    role = str(evidence.get("control_role") or "button")
    diffs: list[str] = list(evidence.get("diffs") or [])
    setup_diffs: list[str] = list(evidence.get("setup_diffs") or [])
    console_errors: list[str] = list(evidence.get("console_errors") or [])
    page_errors: list[str] = list(evidence.get("page_errors") or [])
    downloads: list[str] = list(evidence.get("downloads") or [])
    new_tabs: list[str] = list(evidence.get("new_tabs") or [])
    dialogs: list[str] = list(evidence.get("dialogs") or [])
    blocked_request = bool(evidence.get("blocked_request", False))
    not_found = bool(evidence.get("not_found", False))
    unclear_reason = str(evidence.get("unclear_reason") or "").strip()
    tries = int(evidence.get("tries", 1))
    limitations = list(evidence.get("limitations") or [])

    if not_found:
        return DeterministicVerdict(
            status="not_found",
            reason=f"Control '{name}' could not be located in the fresh isolated browser context.",
            evidence=[f"locator={evidence.get('locator', '')}"],
            confidence="high",
            limitations=["Page layout or dynamic state may differ between scan and isolated test runs."],
        )

    if unclear_reason:
        return DeterministicVerdict(
            status="unclear",
            reason=unclear_reason,
            evidence=diffs[:4] if diffs else ([f"blocked_request={blocked_request}"] if blocked_request else []),
            confidence="medium",
            limitations=limitations or ["Control could not be safely or completely exercised."],
        )

    if console_errors or page_errors:
        return evaluate_code_evidence_match(
            name,
            role,
            expected_change,
            diffs,
            console_errors=console_errors,
            page_errors=page_errors,
            blocked_request=blocked_request,
        )

    if downloads or new_tabs or dialogs:
        event_evidence = [
            *(f"Download: {d}" for d in downloads),
            *(f"New tab: {t}" for t in new_tabs),
            *(f"Dialog: {d}" for d in dialogs),
            *diffs[:4],
        ]
        return DeterministicVerdict(
            status="works",
            reason=f"Interaction triggered observable browser event(s) ({event_evidence[0][:120]}).",
            evidence=event_evidence[:8],
            confidence="high",
            limitations=["File contents or external tab destinations are not inspected automatically."],
        )

    if diffs:
        return evaluate_code_evidence_match(
            name,
            role,
            expected_change,
            diffs,
            blocked_request=blocked_request,
        )

    # Zero diffs on main action.
    if setup_diffs:
        return DeterministicVerdict(
            status="unclear",
            reason="Setup steps changed the page (e.g., live filter), so the final click's effect requires review.",
            evidence=setup_diffs[:6],
            confidence="low",
            limitations=["Live-updating UI during setup steps can mask the tested button's independent effect."],
        )

    if expects_no_change(expected_change):
        return DeterministicVerdict(
            status="works",
            reason="No observable change occurred, matching the expectation that this control produces no change.",
            evidence=["No diffs detected; expectation indicates no change."],
            confidence="medium",
            limitations=["Verified solely via absence of errors and no-change expectation."],
        )

    if role in _ACTIONABLE_NON_IDEMPOTENT_ROLES and tries >= 2:
        return DeterministicVerdict(
            status="broken",
            reason=f"Clicking/interacting with '{name}' produced no observable DOM, style, URL, dialog, download, or storage change across {tries} isolated attempts.",
            evidence=[f"attempts={tries}", "diffs=[]"],
            confidence="medium",
            limitations=[
                "Non-DOM side effects (such as backend-only requests without UI feedback, clipboard writes, or audio) cannot be fully verified automatically."
            ],
        )

    return DeterministicVerdict(
        status="unclear",
        reason=f"No reliable observable change detected for '{name}' after {tries} attempt(s).",
        evidence=[f"attempts={tries}", "diffs=[]"],
        confidence="low",
        limitations=["May require setup steps, authentication, external services, or a repeat confirmation run."],
    )
