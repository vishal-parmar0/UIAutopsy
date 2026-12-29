from __future__ import annotations

import re

from app.models import AuditTotals, Control, Plan, Result

RISKY_PATTERNS = re.compile(
    r"\b("
    r"delete\s+account|remove\s+account|close\s+account|deactivate|"
    r"pay|purchase|buy\s+now|checkout|place\s+order|subscribe|charge|"
    r"send|submit\s+order|publish|post\s+message|transfer|withdraw|"
    r"log\s*out|sign\s*out|revoke|wipe|reset\s+all"
    r")\b",
    re.IGNORECASE,
)


NO_CHANGE_PATTERNS = re.compile(
    r"\b("
    r"no\s+(?:visible\s+|visual\s+|observable\s+|ui\s+|page\s+)?changes?|"
    r"do(?:es)?\s+nothing|"
    r"nothing\s+(?:should\s+|will\s+)?(?:change|happen|updates?|occurs?)|"
    r"(?:should|must|will)\s+(?:not|never)\s+change|"
    r"(?:stay|stays|remain|remains|keep|keeps)\s+(?:the\s+same|unchanged)|"
    r"no\s+(?:effect|response|action|update)|"
    r"no-?op|"
    r"unchanged"
    r")\b",
    re.IGNORECASE,
)

# Guard against sentences like "if no changes, show a warning modal".
VISIBLE_ACTION_OVERRIDE = re.compile(
    r"\b(show|shows|open|opens|display|displays|alert|modal|popup|pop-up|dialog|toast|warning|error|redirect|navigate)\b",
    re.IGNORECASE,
)


def is_risky_control_heuristic(control: Control) -> bool:
    """Flag controls that look destructive even when Gemma is unavailable."""
    return bool(RISKY_PATTERNS.search(control.name or ""))


def expects_no_change(expected_change: str | None) -> bool:
    """Return True when the expected behaviour explicitly states nothing should change."""
    text = (expected_change or "").strip()
    if not text:
        return False
    if not NO_CHANGE_PATTERNS.search(text):
        return False
    if VISIBLE_ACTION_OVERRIDE.search(text):
        return False
    return True


def build_fallback_plan(control: Control) -> Plan:
    """Fallback plan used only when Gemma is unavailable or omits an item."""
    is_textbox = control.role in {"textbox", "searchbox"} and control.tag in {"input", "textarea"}
    expected = (
        f"Typing into '{control.name}' should update the input and show matching page response."
        if is_textbox
        else f"Clicking '{control.name}' should produce a visible change matching its label."
    )
    return Plan(
        control_id=control.id,
        purpose=f"Interact with {control.role} '{control.name}'.",
        expected_change=expected,
        setup_steps=[],
        risky=is_risky_control_heuristic(control),
    )


def compute_totals(
    *,
    found: int,
    tested: int,
    skipped: int,
    results: list[Result],
    missing_count: int,
) -> AuditTotals:
    works = sum(1 for r in results if r.status == "works")
    broken = sum(1 for r in results if r.status == "broken")
    unclear = sum(1 for r in results if r.status == "unclear")
    missing_from_results = sum(1 for r in results if r.status == "missing")
    return AuditTotals(
        found=found,
        tested=tested,
        skipped=skipped,
        works=works,
        broken=broken,
        unclear=unclear,
        missing=max(missing_count, missing_from_results),
    )


def build_code_no_response_result(control: Control, plan: Plan | None, tries: int = 2) -> Result:
    return Result(
        control_id=control.id,
        status="broken",
        decided_by="code",
        reason="No observable change occurred after clicking (confirmed on repeat in a fresh browser context).",
        tries=tries,
        control_name=control.name,
        control_role=control.role,
        expected_change=plan.expected_change if plan else None,
    )


def build_code_expected_no_change_result(control: Control, plan: Plan | None, tries: int = 2) -> Result:
    return Result(
        control_id=control.id,
        status="works",
        decided_by="code",
        reason="No observable change occurred after clicking (confirmed on repeat), matching your expected behaviour.",
        tries=tries,
        control_name=control.name,
        control_role=control.role,
        expected_change=plan.expected_change if plan else None,
    )


def build_code_unclear_result(control: Control, plan: Plan | None, reason: str, tries: int = 1) -> Result:
    return Result(
        control_id=control.id,
        status="unclear",
        decided_by="code",
        reason=reason,
        tries=tries,
        control_name=control.name,
        control_role=control.role,
        expected_change=plan.expected_change if plan else None,
    )


_STOP_WORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "after", "when",
    "will", "should", "must", "would", "could", "can", "click", "clicking", "clicked",
    "button", "link", "control", "page", "app", "open", "opens", "opened", "show",
    "shows", "shown", "display", "displayed", "popup", "pop", "box", "modal", "dialog",
    "window", "overlay", "drawer", "small", "new", "information", "info", "provided",
    "visible", "change", "changes", "changed", "update", "updates", "matching", "label",
    "behaviour", "behavior", "interact", "produce", "appears", "appear", "then", "also",
    "there", "here", "have", "been", "being", "about", "like", "just", "only", "same",
    "element", "item", "items", "list", "value", "text", "typing", "type", "response",
})

_MODAL_INTENT = re.compile(r"\b(modal|pop[\s-]?up|dialog|overlay|drawer|sheet|lightbox|info\s*box|about)\b", re.IGNORECASE)
_THEME_INTENT = re.compile(r"\b(dark\s*mode|light\s*mode|theme|night\s*mode|color\s*scheme|background\s*color)\b", re.IGNORECASE)
_NAV_INTENT = re.compile(r"\b(navigat|redirect|go\s+to|takes?\s+(?:you\s+)?to|route|url|another\s+page|next\s+page|opens?\s+page|home\s+page)\b", re.IGNORECASE)
_DOWNLOAD_INTENT = re.compile(r"\b(download|export|save\s+file|pdf|csv)\b", re.IGNORECASE)
_TAB_INTENT = re.compile(r"\b(new\s+tab|new\s+window|external)\b", re.IGNORECASE)
_DIALOG_INTENT = re.compile(r"\b(alert|confirm|prompt|browser\s+dialog)\b", re.IGNORECASE)
_CLOSE_INTENT = re.compile(r"\b(close|dismiss|hide|cancel)\b", re.IGNORECASE)
_DELETE_INTENT = re.compile(r"\b(delete|remove)\b", re.IGNORECASE)
_CLEAR_INTENT = re.compile(r"\b(clear|empty|wipe|reset)\b", re.IGNORECASE)
_ADD_INTENT = re.compile(r"\b(add|create|insert|append|submit|save)\b", re.IGNORECASE)
_TOGGLE_INTENT = re.compile(r"\b(toggle|check|uncheck|expand|collapse|dropdown|switch|select|tab|filter|activate)\b", re.IGNORECASE)


def _norm_compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _extract_topic_tokens(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9]{3,}", (text or "").lower())
    return [w for w in words if w not in _STOP_WORDS][:10]


def evaluate_code_evidence_match(
    control: Control,
    plan: Plan | None,
    diffs: list[str],
    errors: list[str] | None = None,
) -> tuple[str | None, str]:
    """Generic deterministic evidence checker used ONLY when both Gemma 4 models fail (503/504).

    Never claims to be AI judgement (caller sets decided_by='code'). Returns:
      - ('works', reason) on strong, direct DOM evidence matching expectation/control intent.
      - ('broken', reason) only when a targeted delete/remove clearly removed the wrong item.
      - (None, reason) when ambiguous and human review / Gemma 4 retry is needed.
    """
    err_list = errors or []
    has_runtime_error = any(
        e.lower().startswith(("console error:", "page error:", "outbound request blocked"))
        for e in err_list
    )
    if has_runtime_error:
        return None, "Runtime console/page error occurred during the click; inspect the Steps tab."

    if not diffs:
        return None, "No observable DOM differences were recorded."

    expected = (plan.expected_change if plan else "") or ""
    combined_intent = f"{expected} {control.name or ''}".strip()

    modal_appeared = [d for d in diffs if d.startswith("Modal/dialog appeared:")]
    modal_closed = [d for d in diffs if d.startswith("Modal/dialog closed:")]
    url_changed = [d for d in diffs if d.startswith("URL changed ")]
    body_changed = [d for d in diffs if d.startswith("Body style ")]
    download_triggered = [d for d in diffs if d.startswith("Download triggered:")]
    new_tab_opened = [d for d in diffs if d.startswith("New tab opened:")]
    browser_dialog = [d for d in diffs if d.startswith("Browser dialog shown:")]
    ctrl_state_changed = [d for d in diffs if d.startswith("Control state ")]
    form_changed = [d for d in diffs if d.startswith("Form value ")]
    text_added = [d for d in diffs if d.startswith("Text added ")]
    text_removed = [d for d in diffs if d.startswith("Text removed ")]

    # 1. Modal / popup / dialog (e.g., About button opening an info dialog)
    if modal_appeared and _MODAL_INTENT.search(combined_intent):
        modal_text = " ".join(modal_appeared)
        modal_compact = _norm_compact(modal_text)
        topic_tokens = _extract_topic_tokens(expected)
        # If the user mentioned specific subject words, confirm at least one matches (space-insensitively, e.g. "Task Board" -> "TaskBoard").
        if not topic_tokens or any(_norm_compact(t) in modal_compact for t in topic_tokens):
            return "works", f"Code evidence match (Gemma 4 overloaded): {modal_appeared[0][:160]}"

    # 2. Close / dismiss modal
    if modal_closed and _CLOSE_INTENT.search(combined_intent):
        return "works", f"Code evidence match (Gemma 4 overloaded): {modal_closed[0][:160]}"

    # 3. Theme / dark mode toggle
    if body_changed and _THEME_INTENT.search(combined_intent):
        return "works", f"Code evidence match (Gemma 4 overloaded): {body_changed[0][:160]}"

    # 4. URL navigation / redirect
    if url_changed and (_NAV_INTENT.search(combined_intent) or control.role == "link"):
        return "works", f"Code evidence match (Gemma 4 overloaded): {url_changed[0][:160]}"

    # 5. Download triggered
    if download_triggered and _DOWNLOAD_INTENT.search(combined_intent):
        return "works", f"Code evidence match (Gemma 4 overloaded): {download_triggered[0][:160]}"

    # 6. New tab opened
    if new_tab_opened and _TAB_INTENT.search(combined_intent):
        return "works", f"Code evidence match (Gemma 4 overloaded): {new_tab_opened[0][:160]}"

    # 7. Native alert/confirm/prompt
    if browser_dialog and _DIALOG_INTENT.search(combined_intent):
        return "works", f"Code evidence match (Gemma 4 overloaded): {browser_dialog[0][:160]}"

    # 8. Textbox / searchbox input accepted
    if form_changed and control.role in {"textbox", "searchbox"}:
        return "works", f"Code evidence match (Gemma 4 overloaded): {form_changed[0][:160]}"

    # 9. Targeted Delete / Remove — guard against wrong-row deletion!
    if _DELETE_INTENT.search(control.name or "") and text_removed:
        target_phrase = re.sub(r"^(?:delete|remove)\s+", "", (control.name or "").strip(), flags=re.IGNORECASE).strip()
        removed_blob = " ".join(text_removed)
        if len(target_phrase) >= 3:
            if _norm_compact(target_phrase) in _norm_compact(removed_blob):
                return "works", f"Code evidence match (Gemma 4 overloaded): removed '{target_phrase}' ({text_removed[0][:120]})."
            return (
                "broken",
                f"Code evidence mismatch (Gemma 4 overloaded): clicked '{control.name}', but '{target_phrase}' was not in removed text ({text_removed[0][:120]}).",
            )

    # 10. Clear / empty list
    if _CLEAR_INTENT.search(combined_intent) and text_removed:
        return "works", f"Code evidence match (Gemma 4 overloaded): {text_removed[0][:160]}"

    # 11. Toggle / checkbox / tab / filter control state
    if _TOGGLE_INTENT.search(combined_intent) and (ctrl_state_changed or form_changed):
        proof = (ctrl_state_changed or form_changed)[0]
        return "works", f"Code evidence match (Gemma 4 overloaded): {proof[:160]}"

    # 12. Add / create item
    if _ADD_INTENT.search(combined_intent) and text_added:
        return "works", f"Code evidence match (Gemma 4 overloaded): {text_added[0][:160]}"

    clean_diffs = []
    for d in diffs[:2]:
        compact = " ".join(str(d).split())
        if len(compact) > 160:
            compact = compact[:159].rstrip(" ,;:'\"") + "…"
        clean_diffs.append(compact)
    return None, f"The page visibly updated after clicking ({'; '.join(clean_diffs)})."
