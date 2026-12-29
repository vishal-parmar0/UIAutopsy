from __future__ import annotations

import io
from pathlib import Path

import pytest
from PIL import Image

from app.browser.run import ControlRunEvidence
from app.gemma.client import GemmaUnavailableError
from app.gemma.parse import JudgePayload
from app.judge.rules import expects_no_change
from app.main import _evaluate_single_control
from app.models import Box, Control, Plan
from app.store import MemoryStore, ScanRecord


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (240, 240, 240)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Want No Change", True),
        ("no change should happen", True),
        ("Should do nothing when clicked", True),
        ("Page should remain unchanged", True),
        ("Stay the same", True),
        ("No visible change", True),
        ("no-op", True),
        ("Switches between dark and light theme", False),
        ("Opens the About modal dialog", False),
        ("If no changes are saved, show warning modal", False),
        ("", False),
    ],
)
def test_expects_no_change_detection(text: str, expected: bool) -> None:
    assert expects_no_change(text) is expected


class NoDiffBrowser:
    async def test_control_once(self, _url, control, _setup_steps, _controls_by_id, *, sample_text="sample query"):
        img = _png()
        return ControlRunEvidence(
            control_id=control.id,
            before_image=img,
            after_image=img,
            clicked=True,
            diffs=[],
        )


class MatchingGemma:
    configured = True

    def __init__(self) -> None:
        self.called = False

    async def judge(self, **kwargs):
        self.called = True
        assert "Want No Change" in kwargs["expected_change"]
        return JudgePayload(
            answer="matches",
            reason="Nothing changed after clicking, which matches the expected no-change behaviour.",
        )


class UnavailableGemma:
    configured = True

    async def judge(self, **_kwargs):
        raise GemmaUnavailableError("503")


def _make_scan() -> ScanRecord:
    ctrl = Control(id=1, role="button", name="Toggle dark mode", box=Box(x=0, y=0, w=80, h=32), locator="#theme-btn")
    return ScanRecord(
        scan_id="scan-nc-1",
        url="http://localhost:4000/broken/",
        page_title="Demo",
        screenshot_bytes=None,
        screenshot_image=None,
        design_image_bytes=b"png",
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


@pytest.mark.asyncio
async def test_no_diff_with_want_no_change_uses_gemma_and_marks_works(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    scan = _make_scan()
    ctrl = scan.controls[0]
    plan = Plan(control_id=1, purpose="Test no change", expected_change="Want No Change")
    gemma = MatchingGemma()

    res = await _evaluate_single_control(
        audit_id="audit-nc-1",
        scan=scan,
        ctrl=ctrl,
        plan=plan,
        controls_by_id={1: ctrl},
        store=store,
        browser=NoDiffBrowser(),  # type: ignore[arg-type]
        gemma=gemma,  # type: ignore[arg-type]
    )
    assert gemma.called is True
    assert res.status == "works"
    assert res.decided_by == "ai"


@pytest.mark.asyncio
async def test_no_diff_with_want_no_change_falls_back_to_code_works_when_gemma_down(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    scan = _make_scan()
    ctrl = scan.controls[0]
    plan = Plan(control_id=1, purpose="Test no change", expected_change="Want No Change")

    res = await _evaluate_single_control(
        audit_id="audit-nc-2",
        scan=scan,
        ctrl=ctrl,
        plan=plan,
        controls_by_id={1: ctrl},
        store=store,
        browser=NoDiffBrowser(),  # type: ignore[arg-type]
        gemma=UnavailableGemma(),  # type: ignore[arg-type]
    )
    assert res.status == "works"
    assert res.decided_by == "code"


@pytest.mark.asyncio
async def test_no_diff_with_normal_expectation_still_marks_broken_by_code(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    scan = _make_scan()
    ctrl = scan.controls[0]
    plan = Plan(control_id=1, purpose="Toggle theme", expected_change="Switches page to dark mode")

    res = await _evaluate_single_control(
        audit_id="audit-nc-3",
        scan=scan,
        ctrl=ctrl,
        plan=plan,
        controls_by_id={1: ctrl},
        store=store,
        browser=NoDiffBrowser(),  # type: ignore[arg-type]
        gemma=MatchingGemma(),  # type: ignore[arg-type]
    )
    assert res.status == "broken"
    assert res.decided_by == "code"
