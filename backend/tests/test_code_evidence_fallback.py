from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from app.browser.run import ControlRunEvidence
from app.gemma.client import GemmaClient, GemmaInvalidKeyError
from app.judge.rules import evaluate_code_evidence_match
from app.main import _evaluate_single_control
from app.models import Box, Control, Plan
from app.store import MemoryStore, ScanRecord


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (240, 240, 240)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_gemma_client_fails_over_between_gemma4_models_on_503() -> None:
    client = GemmaClient(api_key="fake-key", model="gemma-4-26b-a4b-it")
    seen_models: list[str] = []

    def fake_call(_contents, _max_output_tokens=1024):
        seen_models.append(client._active_model)
        if client._active_model == "gemma-4-26b-a4b-it":
            raise RuntimeError("503 Service Unavailable")
        return '{"answer":"matches","reason":"Popup opened."}'

    with patch.object(client, "_call_sync", side_effect=fake_call), patch("app.gemma.client.RETRY_DELAYS", (0.01,)):
        res = await client.judge(
            control_name="About",
            control_role="button",
            expected_change="Opens About popup",
            before_image_bytes=_png(),
            after_image_bytes=_png(),
            diffs=["Modal/dialog appeared: 'About TaskBoard'"],
        )

    assert res.answer == "matches"
    assert "gemma-4-26b-a4b-it" in seen_models
    assert "gemma-4-31b-it" in seen_models
    assert client.last_model_used == "gemma-4-31b-it"


@pytest.mark.asyncio
async def test_gemma_client_never_fails_over_on_invalid_key() -> None:
    client = GemmaClient(api_key="bad-key", model="gemma-4-26b-a4b-it")
    seen_models: list[str] = []

    def fake_invalid(_contents, _max_output_tokens=1024):
        seen_models.append(client._active_model)
        raise RuntimeError("401 API_KEY_INVALID")

    with patch.object(client, "_call_sync", side_effect=fake_invalid):
        with pytest.raises(GemmaInvalidKeyError):
            await client.judge(
                control_name="About",
                control_role="button",
                expected_change="Opens popup",
                before_image_bytes=_png(),
                after_image_bytes=_png(),
                diffs=["Modal/dialog appeared: 'About'"],
            )

    assert seen_models == ["gemma-4-26b-a4b-it"]


def test_code_evidence_matches_modal_and_user_expectation() -> None:
    ctrl = Control(id=2, role="button", name="About", box=Box(x=0, y=0, w=80, h=32), locator="#about-btn")
    plan = Plan(
        control_id=2,
        purpose="Open info",
        expected_change="After clicking the About button, it will open a small pop-up box in which the information of the app Task Board be provided",
    )
    status, reason = evaluate_code_evidence_match(
        ctrl,
        plan,
        ["Modal/dialog appeared: 'About TaskBoard TaskBoard is a tiny sample app'"],
        [],
    )
    assert status == "works"
    assert "Modal/dialog appeared" in reason


def test_code_evidence_rejects_mismatched_modal_topic() -> None:
    ctrl = Control(id=2, role="button", name="About", box=Box(x=0, y=0, w=80, h=32), locator="#about-btn")
    plan = Plan(control_id=2, expected_change="Opens a Billing Invoices modal")
    status, _ = evaluate_code_evidence_match(
        ctrl,
        plan,
        ["Modal/dialog appeared: 'About TaskBoard'"],
        [],
    )
    assert status is None


def test_code_evidence_catches_wrong_row_delete_and_passes_right_row() -> None:
    ctrl = Control(id=14, role="button", name="Delete Buy groceries", box=Box(x=0, y=0, w=80, h=32), locator="#del-2")
    plan = Plan(control_id=14, expected_change="Removes the Buy groceries task")

    bad_status, bad_reason = evaluate_code_evidence_match(
        ctrl,
        plan,
        ["Text removed (2 line(s)): 'Review design mockup'; 'Delete'"],
        [],
    )
    assert bad_status == "broken"
    assert "Buy groceries" in bad_reason

    ok_status, _ = evaluate_code_evidence_match(
        ctrl,
        plan,
        ["Text removed (2 line(s)): 'Buy groceries'; 'Delete'"],
        [],
    )
    assert ok_status == "works"


def test_code_evidence_theme_nav_textbox_and_error_guard() -> None:
    theme_ctrl = Control(id=1, role="button", name="Toggle dark mode", box=Box(x=0, y=0, w=80, h=32), locator="#dark")
    assert evaluate_code_evidence_match(
        theme_ctrl,
        Plan(control_id=1, expected_change="Switches theme to dark mode"),
        ["Body style 'bodyClass' changed from '' to 'dark'"],
        [],
    )[0] == "works"

    link_ctrl = Control(id=2, role="link", name="Pricing", box=Box(x=0, y=0, w=80, h=32), locator="a")
    assert evaluate_code_evidence_match(
        link_ctrl,
        Plan(control_id=2, expected_change="Navigate to pricing page"),
        ["URL changed from 'https://example.com/' to 'https://example.com/pricing'"],
        [],
    )[0] == "works"

    input_ctrl = Control(id=3, role="textbox", name="New task", box=Box(x=0, y=0, w=200, h=36), locator="#new", tag="input")
    assert evaluate_code_evidence_match(
        input_ctrl,
        Plan(control_id=3, expected_change="Accepts text input"),
        ["Form value '#new' changed from '' to 'UIAutopsy sample'"],
        [],
    )[0] == "works"

    # Console errors block auto-pass
    assert evaluate_code_evidence_match(
        theme_ctrl,
        Plan(control_id=1, expected_change="Switches theme to dark mode"),
        ["Body style 'bodyClass' changed from '' to 'dark'"],
        ["console error: TypeError: boom"],
    )[0] is None


@pytest.mark.asyncio
async def test_evaluate_single_control_uses_code_evidence_on_503(tmp_path: Path) -> None:
    class ModalBrowser:
        async def test_control_once(self, _url, control, _steps, _by_id, *, sample_text="UIAutopsy sample"):
            return ControlRunEvidence(
                control_id=control.id,
                clicked=True,
                diffs=["Modal/dialog appeared: 'About TaskBoard'"],
                before_image=_png(),
                after_image=_png(),
            )

    class DownGemma:
        configured = True

        async def judge(self, **_kwargs):
            from app.gemma.client import GemmaUnavailableError
            raise GemmaUnavailableError("Both Gemma 4 models returned 503 Service Unavailable")

    ctrl = Control(id=2, role="button", name="About", box=Box(x=0, y=0, w=80, h=32), locator="#about-btn")
    scan = ScanRecord(
        scan_id="scan-ev-1",
        url="http://127.0.0.1:4011/broken/index.html",
        page_title="TaskBoard",
        screenshot_bytes=None,
        screenshot_image=None,
        design_image_bytes=b"",
        requirements="",
        viewport_width=1280,
        viewport_height=720,
        controls=[ctrl],
        omitted_controls=0,
        plans=[],
        missing=[],
        gemma_available=True,
        warning=None,
        controls_note=None,
        owner_hash="owner",
    )
    res = await _evaluate_single_control(
        audit_id="audit-ev-1",
        scan=scan,
        ctrl=ctrl,
        plan=Plan(control_id=2, expected_change="Opens popup showing Task Board info"),
        controls_by_id={2: ctrl},
        store=MemoryStore(base_dir=tmp_path),
        browser=ModalBrowser(),  # type: ignore[arg-type]
        gemma=DownGemma(),  # type: ignore[arg-type]
    )
    assert res.status == "works"
    assert res.decided_by == "code"
    assert "Modal/dialog appeared" in res.reason
