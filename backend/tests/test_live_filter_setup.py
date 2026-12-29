from __future__ import annotations

import io
from pathlib import Path

import pytest
from PIL import Image

from app.browser.run import ControlRunEvidence
from app.gemma.client import GemmaUnavailableError
from app.gemma.parse import JudgePayload
from app.main import _evaluate_single_control
from app.models import Box, Control, Plan, Step
from app.store import MemoryStore, ScanRecord


def _png(color=(240, 240, 240)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), color).save(buf, format="PNG")
    return buf.getvalue()


class LiveFilterBrowser:
    """Simulates a live-search input that already filtered the list during setup."""

    def __init__(self, *, setup_diffs: list[str]) -> None:
        self._setup_diffs = setup_diffs

    async def test_control_once(self, _url, control, _setup_steps, _controls_by_id, *, sample_text="sample query"):
        return ControlRunEvidence(
            control_id=control.id,
            initial_image=_png((255, 255, 255)),
            before_image=_png((230, 240, 255)),
            after_image=_png((230, 240, 255)),
            clicked=True,
            diffs=[],
            setup_diffs=list(self._setup_diffs),
        )


class MatchingGemma:
    configured = True

    def __init__(self) -> None:
        self.received_diffs: list[str] = []

    async def judge(self, **kwargs):
        self.received_diffs = list(kwargs["diffs"])
        return JudgePayload(
            answer="matches",
            reason="The list was already filtered to the typed query during setup, matching the expected behaviour.",
        )


class UnavailableGemma:
    configured = True

    async def judge(self, **_kwargs):
        raise GemmaUnavailableError("503")


def _make_scan() -> ScanRecord:
    c5 = Control(id=5, role="searchbox", name="Search tasks", box=Box(x=0, y=0, w=200, h=36), locator="#search-input", tag="input")
    c6 = Control(id=6, role="button", name="Search", box=Box(x=210, y=0, w=70, h=36), locator="#search-btn", tag="button")
    return ScanRecord(
        scan_id="scan-lf-1",
        url="http://localhost:4000/fixed/",
        page_title="TaskBoard",
        screenshot_bytes=None,
        screenshot_image=None,
        design_image_bytes=b"png",
        requirements="",
        viewport_width=1280,
        viewport_height=720,
        controls=[c5, c6],
        omitted_controls=0,
        plans=[],
        missing=[],
        gemma_available=True,
        warning=None,
        controls_note=None,
        owner_hash="owner",
    )


@pytest.mark.asyncio
async def test_live_filter_setup_diff_sent_to_gemma_and_marks_works(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    scan = _make_scan()
    by_id = {c.id: c for c in scan.controls}
    plan = Plan(
        control_id=6,
        purpose="Filter list",
        expected_change="Only matching item remains visible",
        setup_steps=[Step(kind="type", control_id=5, text="Review design mockup")],
    )
    gemma = MatchingGemma()

    res = await _evaluate_single_control(
        audit_id="audit-lf-1",
        scan=scan,
        ctrl=by_id[6],
        plan=plan,
        controls_by_id=by_id,
        store=store,
        browser=LiveFilterBrowser(setup_diffs=["Text removed (2 line(s)): 'Buy groceries'"]),  # type: ignore[arg-type]
        gemma=gemma,  # type: ignore[arg-type]
    )
    assert res.status == "works"
    assert res.decided_by == "ai"
    assert any("[During setup before click]" in d for d in gemma.received_diffs)


@pytest.mark.asyncio
async def test_live_filter_setup_diff_marks_unclear_when_gemma_unavailable(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    scan = _make_scan()
    by_id = {c.id: c for c in scan.controls}
    plan = Plan(
        control_id=6,
        purpose="Filter list",
        expected_change="Only matching item remains visible",
        setup_steps=[Step(kind="type", control_id=5, text="Review design mockup")],
    )

    res = await _evaluate_single_control(
        audit_id="audit-lf-2",
        scan=scan,
        ctrl=by_id[6],
        plan=plan,
        controls_by_id=by_id,
        store=store,
        browser=LiveFilterBrowser(setup_diffs=["Text removed (2 line(s)): 'Buy groceries'"]),  # type: ignore[arg-type]
        gemma=UnavailableGemma(),  # type: ignore[arg-type]
    )
    assert res.status == "unclear"
    assert res.decided_by == "code"


@pytest.mark.asyncio
async def test_dead_search_without_live_filter_setup_diff_still_broken(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    scan = _make_scan()
    by_id = {c.id: c for c in scan.controls}
    plan = Plan(
        control_id=6,
        purpose="Filter list",
        expected_change="Only matching item remains visible",
        setup_steps=[Step(kind="type", control_id=5, text="Review design mockup")],
    )
    gemma = MatchingGemma()

    res = await _evaluate_single_control(
        audit_id="audit-lf-3",
        scan=scan,
        ctrl=by_id[6],
        plan=plan,
        controls_by_id=by_id,
        store=store,
        browser=LiveFilterBrowser(setup_diffs=[]),  # type: ignore[arg-type]
        gemma=gemma,  # type: ignore[arg-type]
    )
    assert res.status == "broken"
    assert res.decided_by == "code"
