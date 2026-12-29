from __future__ import annotations

import pytest

from app.browser.state import StateSnapshot, compute_state_diff, detect_idle_noise
from app.gemma.parse import ModelParseError, extract_json_object, parse_judge_reply, parse_understand_reply
from app.judge.verdict import map_single_answer, resolve_judgement
from app.models import Box, Control


def _ctrl(cid: int, role: str, name: str) -> Control:
    return Control(
        id=cid,
        role=role,
        name=name,
        box=Box(x=10, y=10 * cid, w=100, h=32),
        locator=f"#ctrl-{cid}",
    )


def test_state_diff_ignores_idle_clock_noise() -> None:
    idle_a = StateSnapshot(visible_text="Dashboard\n12:00:01\nBuy groceries")
    idle_b = StateSnapshot(visible_text="Dashboard\n12:00:02\nBuy groceries")
    noise = detect_idle_noise(idle_a, idle_b)
    after_no_effect = StateSnapshot(visible_text="Dashboard\n12:00:03\nBuy groceries")
    assert compute_state_diff(idle_b, after_no_effect, noise=noise) == []

    # Wait: newly added unique text line NOT in idle_a/idle_b should still be caught
    after_real = StateSnapshot(visible_text="Dashboard\n12:00:03\nBuy groceries\nModal opened")
    diffs = compute_state_diff(idle_b, after_real, noise=noise)
    assert any("Modal opened" in d for d in diffs)


def test_state_diff_detects_dark_mode_and_deleted_task() -> None:
    before = StateSnapshot(
        visible_text="Buy groceries\nFinish slides\nDelete\nDelete",
        body_style={"bodyClass": "", "backgroundColor": "rgb(244, 246, 251)"},
    )
    after = StateSnapshot(
        visible_text="Buy groceries\nDelete",
        body_style={"bodyClass": "dark", "backgroundColor": "rgb(15, 23, 42)"},
    )
    diffs = compute_state_diff(before, after)
    assert any("Finish slides" in d for d in diffs)
    assert any("bodyClass" in d for d in diffs)


def test_state_diff_empty_when_identical() -> None:
    snap = StateSnapshot(
        url="https://example.com",
        title="App",
        visible_text="Hello\nWorld",
        body_style={"bodyClass": ""},
    )
    assert compute_state_diff(snap, snap) == []


def test_verdict_mapping_and_repeat_rules() -> None:
    assert map_single_answer("matches") == "works"
    assert map_single_answer("does_not_match") == "broken"
    assert map_single_answer("unsure") == "unclear"

    assert resolve_judgement("matches", "Task added.")[0] == "works"
    assert resolve_judgement("unsure", "Hard to see.")[0] == "unclear"
    assert resolve_judgement("does_not_match", "Wrong task removed.")[0] == "unclear"
    status, reason, tries = resolve_judgement(
        "does_not_match", "Wrong task removed.", "does_not_match", "Still wrong task removed."
    )
    assert status == "broken"
    assert tries == 2
    assert "confirmed on repeat" in reason

    status2, _, tries2 = resolve_judgement("does_not_match", "Bad.", "matches", "Good.")
    assert status2 == "unclear"
    assert tries2 == 2


def test_parse_understand_filters_bad_ids_and_limits_steps() -> None:
    controls = [_ctrl(1, "textbox", "Search tasks"), _ctrl(2, "button", "Search"), _ctrl(3, "button", "Delete account")]
    raw = """```json
    {
      "plans": [
        {
          "control_id": 2,
          "purpose": "Filter tasks",
          "expected_change": "Task list filters to match query",
          "setup_steps": [
            {"kind": "type", "control_id": 1, "text": "groceries"},
            {"kind": "click", "control_id": 999},
            {"kind": "click", "control_id": 2},
            {"kind": "click", "control_id": 2},
            {"kind": "click", "control_id": 2},
            {"kind": "click", "control_id": 2},
            {"kind": "click", "control_id": 2},
            {"kind": "click", "control_id": 2}
          ],
          "risky": false
        },
        {
          "control_id": 99,
          "purpose": "Hallucinated control",
          "expected_change": "Nothing",
          "setup_steps": [],
          "risky": false
        }
      ],
      "missing": ["Export button"]
    }
    ```"""
    plans, missing = parse_understand_reply(raw, controls)
    assert len(plans) == 3
    search_plan = next(p for p in plans if p.control_id == 2)
    # Clamped to max 6 and hallucinated id 999 dropped.
    assert len(search_plan.setup_steps) == 5
    assert all(s.control_id in {1, 2, 3} for s in search_plan.setup_steps)
    # Heuristic marks "Delete account" risky even if omitted by Gemma.
    del_plan = next(p for p in plans if p.control_id == 3)
    assert del_plan.risky is True
    assert missing == ["Export button"]


def test_parse_invalid_model_replies_raise() -> None:
    with pytest.raises(ModelParseError):
        extract_json_object("Sorry, I cannot help with that.")
    with pytest.raises(ModelParseError):
        parse_judge_reply('{"answer": "maybe", "reason": "bad enum"}')
    with pytest.raises(ModelParseError):
        parse_understand_reply('{"plans": [{"control_id": 1, "setup_steps": [{"kind": "eval", "control_id": 1}]}]}', [_ctrl(1, "button", "Go")])
