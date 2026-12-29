from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.browser.run import ControlRunEvidence
from app.config import Settings
from app.gemma.client import GemmaClient
from app.main import create_app
from app.models import Box, Control, Plan, Step
from app.store import MemoryStore, ScanRecord


class RecordingBrowser:
    def __init__(self) -> None:
        self.calls: list[tuple[int, list[Step]]] = []

    def is_ready(self) -> bool:
        return True

    async def test_control_once(self, _url, control, setup_steps, _controls_by_id, *, sample_text="UIAutopsy sample"):
        self.calls.append((control.id, list(setup_steps)))
        return ControlRunEvidence(
            control_id=control.id,
            before_image=None,
            after_image=None,
            clicked=True,
            diffs=["Text removed (2 line(s))"] if setup_steps else [],
        )


def _make_client(tmp_path: Path):
    settings = Settings(
        gemini_api_key="",
        gemma_model="gemma-4-26b-a4b-it",
        access_password="secret",
        frontend_origin="http://localhost:3000",
        allow_local=True,
        temp_dir=tmp_path,
    )
    store = MemoryStore(base_dir=tmp_path)
    browser = RecordingBrowser()
    app = create_app(
        settings=settings,
        browser_manager=browser,  # type: ignore[arg-type]
        gemma_client=GemmaClient(api_key="", model="gemma-4-26b-a4b-it"),
        store=store,
    )
    client = TestClient(app)
    headers = {"X-Access-Code": "secret"}

    from app.security import compute_owner_hash

    owner = compute_owner_hash(store.owner_secret, "code", "secret")
    c5 = Control(id=5, role="searchbox", name="Search tasks", box=Box(x=0, y=0, w=200, h=36), locator="#search-input", tag="input")
    c6 = Control(id=6, role="button", name="Search", box=Box(x=210, y=0, w=80, h=36), locator="#search-btn", tag="button")
    scan = ScanRecord(
        scan_id="scan-setup-1",
        url="http://localhost:3000/demo/fixed",
        page_title="TaskBoard",
        screenshot_bytes=None,
        screenshot_image=None,
        design_image_bytes=b"png",
        requirements="",
        viewport_width=1280,
        viewport_height=720,
        controls=[c5, c6],
        omitted_controls=0,
        plans=[
            Plan(control_id=5, purpose="Search input", expected_change="Filters", setup_steps=[]),
            Plan(control_id=6, purpose="Search button", expected_change="Filters tasks", setup_steps=[]),
        ],
        missing=[],
        gemma_available=False,
        warning=None,
        controls_note=None,
        owner_hash=owner,
    )
    store.save_scan(scan)
    return client, headers, browser


def test_audit_and_retest_apply_custom_setup_steps(tmp_path: Path) -> None:
    client, headers, browser = _make_client(tmp_path)

    # Reject unknown control ID in setup step
    bad = client.post(
        "/audits",
        headers=headers,
        json={
            "scan_id": "scan-setup-1",
            "control_ids": [6],
            "setup_steps_overrides": {"6": [{"kind": "type", "control_id": 999, "text": "x"}]},
        },
    )
    assert bad.status_code == 422

    # Reject > 6 setup steps
    too_many = client.post(
        "/audits",
        headers=headers,
        json={
            "scan_id": "scan-setup-1",
            "control_ids": [6],
            "setup_steps_overrides": {"6": [{"kind": "click", "control_id": 5}] * 7},
        },
    )
    assert too_many.status_code == 422

    # Valid override runs step before clicking #6
    resp = client.post(
        "/audits",
        headers=headers,
        json={
            "scan_id": "scan-setup-1",
            "control_ids": [6],
            "expected_overrides": {"6": "Only tasks matching groceries remain"},
            "setup_steps_overrides": {"6": [{"kind": "type", "control_id": 5, "text": "groceries"}]},
        },
    )
    assert resp.status_code == 200, resp.text
    audit_id = resp.json()["audit_id"]

    # Wait for audit to finish (TestClient runs background task before returning or shortly after)
    import time

    audit = None
    for _ in range(30):
        g = client.get(f"/audits/{audit_id}", headers=headers)
        assert g.status_code == 200
        audit = g.json()
        if audit["state"] == "done":
            break
        time.sleep(0.05)

    assert audit is not None and audit["state"] == "done"
    assert browser.calls[0][0] == 6
    assert len(browser.calls[0][1]) == 1
    assert browser.calls[0][1][0].kind == "type"
    assert browser.calls[0][1][0].control_id == 5
    assert browser.calls[0][1][0].text == "groceries"
    p6 = next(p for p in audit["plans"] if p["control_id"] == 6)
    assert len(p6["setup_steps"]) == 1

    # Retest with updated setup step
    r2 = client.post(
        f"/audits/{audit_id}/retest",
        headers=headers,
        json={
            "control_id": 6,
            "expected_change": "Only matching task shown",
            "setup_steps": [
                {"kind": "type", "control_id": 5, "text": "design"},
                {"kind": "click", "control_id": 5},
            ],
        },
    )
    assert r2.status_code == 200, r2.text
    updated = r2.json()
    p6_after = next(p for p in updated["plans"] if p["control_id"] == 6)
    assert len(p6_after["setup_steps"]) == 2
    assert p6_after["setup_steps"][0]["text"] == "design"
    assert p6_after["setup_steps"][1]["kind"] == "click"
    assert len(browser.calls[-1][1]) == 2
