from __future__ import annotations

import io
import json
import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.browser.run import BrowserManager, ControlRunEvidence, ScanPageData
from app.config import Settings
from app.gemma.client import GemmaClient, GemmaUnavailableError
from app.gemma.parse import JudgePayload
from app.main import create_app
from app.models import Control, Plan
from app.store import MemoryStore


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 210, 220)).save(buf, format="PNG")
    return buf.getvalue()


class FakeBrowser(BrowserManager):
    def __init__(self) -> None:
        super().__init__(allow_local=True)

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    def is_ready(self) -> bool:
        return True

    async def scan_page(self, url: str, on_progress=None, *, section: str = "full", batch_offset: int = 0) -> ScanPageData:
        if on_progress:
            await on_progress(25, "Opening headless Chromium...")
            await on_progress(60, "Found 1 control...")
        return ScanPageData(
            url=url,
            page_title="Demo",
            screenshot_bytes=_png_bytes(),
            viewport_width=1280,
            viewport_height=720,
            controls=[Control(id=1, role="button", name="Add Element", box={"x": 10, "y": 10, "w": 100, "h": 36}, locator="#add")],
            omitted_controls=0,
        )

    async def test_control_once(self, url, control, setup_steps, controls_by_id, *, sample_text="UIAutopsy sample") -> ControlRunEvidence:
        shot = _png_bytes()
        return ControlRunEvidence(
            control_id=control.id,
            clicked=True,
            diffs=["text added: Delete"],
            before_image=shot,
            after_image=shot,
        )


class FakeGemmaChat(GemmaClient):
    def __init__(self, *, fail: bool = False) -> None:
        super().__init__(api_key="", model="gemma-4-26b-a4b-it")
        self._fail = fail
        self.seen_expected: list[str] = []
        self.seen_purposes: list[str] = []
        self.seen_chat_context: list[dict | None] = []

    @property
    def configured(self) -> bool:
        return True

    async def understand(self, **kwargs):
        controls = kwargs["controls"]
        return [Plan(control_id=c.id, purpose="Add item", expected_change="Default expectation") for c in controls], []

    async def judge(self, **kwargs):
        self.seen_expected.append(kwargs["expected_change"])
        self.seen_purposes.append(kwargs.get("control_purpose", ""))
        return JudgePayload(answer="matches", reason="Matched the custom expectation.")

    async def chat(self, **kwargs) -> str:
        if self._fail:
            raise GemmaUnavailableError("Gemma 4 unavailable")
        self.seen_chat_context.append(kwargs.get("context_summary"))
        return "From the scan, button #1 Add Element adds a new item."


def _make_app(tmp_path: Path, gemma: FakeGemmaChat):
    cfg = Settings(
        gemini_api_key="",
        gemma_model="gemma-4-26b-a4b-it",
        access_password="secret",
        frontend_origin="http://localhost:3000",
        allow_local=True,
        temp_dir=tmp_path,
    )
    store = MemoryStore(base_dir=tmp_path)
    return create_app(cfg, browser_manager=FakeBrowser(), gemma_client=gemma, store=store)


def test_async_scan_job_progress_and_expected_override(tmp_path: Path):
    gemma = FakeGemmaChat()
    app = _make_app(tmp_path, gemma)

    with TestClient(app) as client:
        unauth = client.post(
            "/scans",
            data={"url": "http://localhost:5000", "requirements": ""},
            files={"image": ("d.png", _png_bytes(), "image/png")},
        )
        assert unauth.status_code == 401

        start = client.post(
            "/scans",
            headers={"X-Access-Password": "secret"},
            data={"url": "http://localhost:5000", "requirements": ""},
            files={"image": ("d.png", _png_bytes(), "image/png")},
        )
        assert start.status_code == 200
        scan_id = start.json()["scan_id"]
        assert start.json()["progress"] >= 10

        final = None
        last_body = None
        for _ in range(40):
            poll = client.get(f"/scans/{scan_id}", headers={"X-Access-Password": "secret"})
            assert poll.status_code == 200
            last_body = poll.json()
            if last_body["state"] == "done":
                final = last_body
                break
            time.sleep(0.05)

        assert final is not None, f"scan did not finish: {last_body}"
        assert final["progress"] == 100
        assert len(final["result"]["controls"]) == 1

        custom = "Clicking Add Element creates a Delete button below it."
        custom_purpose = "Add a temporary row inside the list container."
        created = client.post(
            "/audits",
            headers={"X-Access-Password": "secret"},
            json={
                "scan_id": scan_id,
                "control_ids": [1],
                "expected_overrides": {"1": custom},
                "purpose_overrides": {"1": custom_purpose},
            },
        )
        assert created.status_code == 200
        audit_id = created.json()["audit_id"]

        audit_done = None
        for _ in range(40):
            r = client.get(f"/audits/{audit_id}", headers={"X-Access-Password": "secret"})
            assert r.status_code == 200
            if r.json()["state"] == "done":
                audit_done = r.json()
                break
            time.sleep(0.05)

        assert audit_done is not None
        assert gemma.seen_expected == [custom]
        assert gemma.seen_purposes == [custom_purpose]
        assert audit_done["results"][0]["expected_change"] == custom
        assert audit_done["plans"][0]["purpose"] == custom_purpose

        # Re-audit this single control after audit finishes with new personalized purpose & expectation
        unauth_rt = client.post(f"/audits/{audit_id}/retest", json={"control_id": 1, "purpose": "x"})
        assert unauth_rt.status_code == 401

        bad_rt = client.post(
            f"/audits/{audit_id}/retest",
            headers={"X-Access-Password": "secret"},
            json={"control_id": 999, "purpose": "nope"},
        )
        assert bad_rt.status_code == 422

        new_purpose = "Open quick-add item dialog"
        new_expected = "A Delete button appears right below."
        rt = client.post(
            f"/audits/{audit_id}/retest",
            headers={"X-Access-Password": "secret"},
            json={"control_id": 1, "purpose": new_purpose, "expected_change": new_expected},
        )
        assert rt.status_code == 200
        rt_body = rt.json()
        assert gemma.seen_purposes[-1] == new_purpose
        assert gemma.seen_expected[-1] == new_expected
        assert rt_body["plans"][0]["purpose"] == new_purpose
        assert rt_body["results"][0]["expected_change"] == new_expected
        assert rt_body["totals"]["tested"] == 1


def test_chat_endpoint_with_context_and_errors(tmp_path: Path):
    gemma = FakeGemmaChat()
    app = _make_app(tmp_path, gemma)

    with TestClient(app) as client:
        unauth = client.post("/chat", data={"message": "hello"})
        assert unauth.status_code == 401

        bad_ext = client.post(
            "/chat",
            headers={"X-Access-Password": "secret"},
            data={"message": "check this"},
            files={"code_files": ("virus.exe", b"MZ", "application/octet-stream")},
        )
        assert bad_ext.status_code == 422

        start = client.post(
            "/scans",
            headers={"X-Access-Password": "secret"},
            data={"url": "http://localhost:5000", "requirements": ""},
            files={"image": ("d.png", _png_bytes(), "image/png")},
        )
        scan_id = start.json()["scan_id"]
        for _ in range(40):
            if client.get(f"/scans/{scan_id}", headers={"X-Access-Password": "secret"}).json()["state"] == "done":
                break
            time.sleep(0.05)

        ok = client.post(
            "/chat",
            headers={"X-Access-Password": "secret"},
            data={
                "message": "What does Add Element do?",
                "scan_id": scan_id,
                "selected_control_id": "1",
                "history": json.dumps([{"role": "user", "text": "hi"}]),
            },
        )
        assert ok.status_code == 200
        assert ok.json()["used_context"] is True
        assert "Add Element" in ok.json()["reply"]
        assert gemma.seen_chat_context[0]["selected_control_id"] == 1


def test_chat_unavailable_returns_503(tmp_path: Path):
    app = _make_app(tmp_path, FakeGemmaChat(fail=True))
    with TestClient(app) as client:
        r = client.post(
            "/chat",
            headers={"X-Access-Password": "secret"},
            data={"message": "Explain this error"},
        )
        assert r.status_code == 503
