"""Unit tests for state snapshot redaction, idle noise filtering, diffs, and verdict rules."""

from __future__ import annotations

import io

from PIL import Image

from app.browser.state import (
    compute_state_diff,
    detect_idle_noise,
    draw_control_outline,
    redact_state_snapshot,
)
from app.judge.rules import (
    build_fallback_plan,
    classify_deterministic_evidence,
    evaluate_code_evidence_match,
    expects_no_change,
    is_destructive_or_payment_label,
)
from app.judge.verdict import compute_audit_totals, format_audit_summary
from app.models import AuditResult, Box, Control, DeterministicVerdict, MissingItem


def _make_control(cid: int = 1, name: str = "Save", role: str = "button", **kw) -> Control:
    return Control(
        id=cid,
        role=role,
        name=name,
        box=Box(x=10, y=20, w=80, h=30),
        locator=f"#{role}-{cid}",
        tag=kw.get("tag", "button"),
        disabled=kw.get("disabled", False),
        href=kw.get("href"),
        input_type=kw.get("input_type"),
    )


def test_redact_state_snapshot_scrubs_secrets_and_jwts() -> None:
    snap = {
        "text": "Welcome Bearer supersecret-token-12345 and eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signature123",
        "local_storage": {
            "theme": "dark",
            "auth_token": "secret-value",
            "apiKey": "abc1234567890",
            "note": "Bearer another-secret-9999",
        },
        "form_values": {
            "input:password": "hunter2",
            "input:user": "alice",
        },
    }
    clean = redact_state_snapshot(snap)
    assert clean["local_storage"]["theme"] == "dark"
    assert clean["local_storage"]["auth_token"] == "[redacted]"
    assert clean["local_storage"]["apiKey"] == "[redacted]"
    assert "another-secret-9999" not in clean["local_storage"]["note"]
    assert clean["form_values"]["input:password"] == "[redacted]"
    assert clean["form_values"]["input:user"] == "alice"
    assert "supersecret-token-12345" not in clean["text"]
    assert "signature123" not in clean["text"]


def test_dynamic_noise_timestamps_uuids_and_idle_mutations_ignored() -> None:
    base = {
        "url": "http://localhost/app",
        "title": "App",
        "theme": {"data_theme": "light", "body_bg": "rgb(255,255,255)"},
        "text": "Clock 12:30:01 ID 123e4567-e89b-12d3-a456-426614174000",
        "headings": ["Home"],
        "list_items": ["One"],
        "dialogs": [],
        "feedback": [],
        "invalid_count": 0,
        "control_states": {"button:Tick": {"visible": True}},
        "form_values": {},
        "local_storage": {"heartbeat": "1"},
    }
    ticked = {
        **base,
        "text": "Clock 12:30:02 ID 987e6543-e21b-12d3-a456-426614174999",
        "local_storage": {"heartbeat": "2"},
    }
    noise = detect_idle_noise(base, ticked)
    assert "ls:heartbeat" in noise
    diffs = compute_state_diff(base, ticked, noise=noise)
    assert diffs == []


def test_state_diff_captures_url_theme_dialog_list_and_control_changes() -> None:
    before = {
        "url": "http://localhost/a",
        "title": "A",
        "theme": {"data_theme": "light", "html_class": "", "body_class": "", "html_bg": "#fff", "body_bg": "#fff", "body_color": "#000"},
        "text": "Items",
        "headings": ["A"],
        "list_items": ["Task 1", "Task 2"],
        "dialogs": [],
        "feedback": [],
        "invalid_count": 0,
        "control_states": {"input:Check": {"visible": True, "checked": False}},
        "form_values": {"input:Check": "unchecked"},
        "local_storage": {"mode": "light"},
    }
    after = {
        **before,
        "url": "http://localhost/b",
        "theme": {**before["theme"], "data_theme": "dark"},
        "dialogs": ["About modal"],
        "list_items": ["Task 1"],
        "feedback": ["Deleted Task 2"],
        "invalid_count": 1,
        "control_states": {"input:Check": {"visible": True, "checked": True}},
        "form_values": {"input:Check": "checked"},
        "local_storage": {"mode": "dark"},
    }
    diffs = compute_state_diff(
        before,
        after,
        events={"downloads": ["report.csv"], "new_tabs": ["http://localhost/help"], "dialogs": ["alert: ok"]},
    )
    joined = "\n".join(diffs)
    assert "URL changed:" in joined
    assert "Theme/style data_theme changed:" in joined
    assert "Dialog opened:" in joined
    assert "Removed item: 'Task 2'" in joined
    assert "checked changed: False -> True" in joined
    assert "localStorage mode changed:" in joined
    assert "Download triggered: report.csv" in joined
    assert "New tab opened:" in joined
    assert "Browser dialog: alert: ok" in joined


def test_draw_control_outline_produces_valid_png() -> None:
    img = Image.new("RGB", (200, 120), (240, 240, 240))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    outlined = draw_control_outline(buf.getvalue(), {"x": 20, "y": 30, "w": 60, "h": 24}, 7)
    with Image.open(io.BytesIO(outlined)) as out:
        assert out.format == "PNG"
        assert out.size == (200, 120)
        assert out.getpixel((20, 30)) == (233, 182, 59)


def test_destructive_label_guard_and_fallback_plan() -> None:
    assert is_destructive_or_payment_label("Pay now", "button") is True
    assert is_destructive_or_payment_label("Delete account", "button") is True
    assert is_destructive_or_payment_label("Checkout", "link") is True
    # Generic item deletion in TaskBoard stays safe inside isolated contexts.
    assert is_destructive_or_payment_label("Delete Review design mockup", "button") is False

    plan = build_fallback_plan(_make_control(1, "Pay now", "button"))
    assert plan.risky is True
    assert expects_no_change("Does nothing when already active") is True


def test_evaluate_code_evidence_anti_wrong_row_delete_and_runtime_errors() -> None:
    wrong_row = evaluate_code_evidence_match(
        "Delete Review design mockup",
        "button",
        "Deletes Review design mockup",
        ["List item count changed: 5 -> 4", "Removed item: 'Ship v1 API docs'"],
    )
    assert wrong_row.status == "broken"
    assert "different row" in wrong_row.reason.lower()

    right_row = evaluate_code_evidence_match(
        "Delete Review design mockup",
        "button",
        "Deletes Review design mockup",
        ["List item count changed: 5 -> 4", "Removed item: 'Review design mockup'"],
    )
    assert right_row.status == "works"

    err_verdict = evaluate_code_evidence_match(
        "Submit",
        "button",
        "Submits form",
        ["Status/feedback updated: 'Saved'"],
        console_errors=["TypeError: undefined is not a function"],
    )
    assert err_verdict.status == "broken"
    assert err_verdict.confidence == "high"

    blocked = evaluate_code_evidence_match(
        "Fetch",
        "button",
        "Loads data",
        [],
        blocked_request=True,
    )
    assert blocked.status == "unclear"


def test_classify_deterministic_evidence_covers_all_verdicts() -> None:
    assert classify_deterministic_evidence(
        {"control_name": "Ghost", "control_role": "button", "locator": "#g", "not_found": True}
    ).status == "not_found"

    assert classify_deterministic_evidence(
        {"control_name": "Ext", "control_role": "link", "unclear_reason": "Skipped external link"}
    ).status == "unclear"

    assert classify_deterministic_evidence(
        {"control_name": "Dead", "control_role": "button", "diffs": [], "tries": 2}
    ).status == "broken"

    assert classify_deterministic_evidence(
        {"control_name": "Dead", "control_role": "button", "diffs": [], "tries": 1}
    ).status == "unclear"

    assert classify_deterministic_evidence(
        {"control_name": "LiveFilter", "control_role": "button", "diffs": [], "setup_diffs": ["List item count changed: 5 -> 1"], "tries": 2}
    ).status == "unclear"

    assert classify_deterministic_evidence(
        {"control_name": "Export", "control_role": "button", "downloads": ["data.csv"], "tries": 1}
    ).status == "works"

    assert classify_deterministic_evidence(
        {"control_name": "Static", "control_role": "button", "diffs": [], "tries": 1},
        expected_change="Already active; no change expected.",
    ).status == "works"


def test_totals_and_honest_summary() -> None:
    results = [
        AuditResult(
            control_id=1,
            status="works",
            decided_by="code",
            reason="ok",
            deterministic_verdict=DeterministicVerdict(status="works", reason="ok"),
        ),
        AuditResult(
            control_id=2,
            status="broken",
            decided_by="code",
            reason="no-op",
            deterministic_verdict=DeterministicVerdict(status="broken", reason="no-op"),
        ),
        AuditResult(
            control_id=3,
            status="unclear",
            decided_by="code",
            reason="external",
            deterministic_verdict=DeterministicVerdict(status="unclear", reason="external"),
        ),
        AuditResult(
            control_id=4,
            status="not_found",
            decided_by="code",
            reason="missing",
            deterministic_verdict=DeterministicVerdict(status="not_found", reason="missing"),
        ),
    ]
    totals = compute_audit_totals(10, results, [MissingItem(name="Help")])
    assert totals.found == 10
    assert totals.tested == 4
    assert totals.skipped == 6
    assert totals.works == 1
    assert totals.broken == 1
    assert totals.unclear == 1
    assert totals.not_found == 1
    assert totals.missing == 1
    assert format_audit_summary(totals) == "1 of 4 tested controls passed."
    assert "Cancelled after 4 of 10" in format_audit_summary(totals, cancelled=True, total_selected=10)
