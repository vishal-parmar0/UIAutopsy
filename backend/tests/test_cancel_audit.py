from __future__ import annotations

import asyncio
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.browser.run import ControlRunEvidence
from app.config import Settings
from app.main import create_app
from app.models import Box, Control, Plan
from app.security import compute_owner_hash
from app.store import MemoryStore, ScanRecord


class SlowFakeBrowser:
    def __init__(self, delay: float = 0.5) -> None:
        self.delay = delay
        self.calls = 0

    async def test_control_once(self, _url, ctrl, _steps, _controls_by_id, sample_text="UIAutopsy sample"):
        self.calls += 1
        await asyncio.sleep(self.delay)
        return ControlRunEvidence(
            control_id=ctrl.id,
            before_image=b"before",
            after_image=b"after",
            diffs=[],
        )


class DummyGemma:
    configured = False
    model = "gemma-4-26b-a4b-it"


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_api_key="",
        gemma_model="gemma-4-26b-a4b-it",
        access_password="secret",
        frontend_origin="http://localhost:3000",
        allow_local=True,
        port=8000,
        rate_limit_requests=60,
        rate_limit_window_seconds=60,
        temp_dir=tmp_path,
    )


def _seed_scan(store: MemoryStore, code: str) -> str:
    controls = [
        Control(id=i, role="button", name=f"Btn {i}", box=Box(x=10, y=i * 30, w=80, h=24), locator=f"#b{i}")
        for i in range(1, 5)
    ]
    plans = [Plan(control_id=c.id, purpose=f"Test {c.name}", expected_change="changes") for c in controls]
    scan_id = store.new_id()
    owner_hash = compute_owner_hash(store.owner_secret, "code", code)
    store.save_scan(
        ScanRecord(
            scan_id=scan_id,
            url="http://localhost:3000/demo/broken",
            page_title="Demo",
            screenshot_bytes=None,
            screenshot_image=None,
            design_image_bytes=b"img",
            requirements="",
            viewport_width=1280,
            viewport_height=720,
            controls=controls,
            omitted_controls=0,
            plans=plans,
            missing=[],
            gemma_available=False,
            warning=None,
            controls_note=None,
            owner_hash=owner_hash,
        )
    )
    return scan_id


def test_cancel_running_audit_keeps_partial_results_and_releases_slot(tmp_path: Path):
    store = MemoryStore(base_dir=tmp_path)
    browser = SlowFakeBrowser(delay=0.25)
    app = create_app(
        settings=_make_settings(tmp_path),
        browser_manager=browser,
        gemma_client=DummyGemma(),
        store=store,
    )
    scan_id = _seed_scan(store, "secret")
    headers = {"X-Access-Code": "secret"}

    with TestClient(app) as client:
        # Wrong code cannot cancel
        started = client.post("/audits", headers=headers, json={"scan_id": scan_id, "control_ids": [1, 2, 3, 4]})
        assert started.status_code == 200
        audit_id = started.json()["audit_id"]

        # Wait until at least 1 control starts (and maybe finishes)
        time.sleep(0.35)
        denied = client.post(f"/audits/{audit_id}/cancel", headers={"X-Access-Code": "wrong"})
        assert denied.status_code == 401

        # Owner cancels mid-audit
        cancelled = client.post(f"/audits/{audit_id}/cancel", headers=headers)
        assert cancelled.status_code == 200
        data = cancelled.json()
        assert data["state"] == "done"
        assert data["message"].startswith("Cancelled after ")
        assert len(data["results"]) < 4

        # Slot is immediately released so a fresh audit succeeds instead of 503 busy
        second = client.post("/audits", headers=headers, json={"scan_id": scan_id, "control_ids": [1]})
        assert second.status_code == 200

        # Idempotent cancel on already-done audit returns 200 cleanly
        again = client.post(f"/audits/{audit_id}/cancel", headers=headers)
        assert again.status_code == 200
        assert again.json()["state"] == "done"
