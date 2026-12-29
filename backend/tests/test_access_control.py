from __future__ import annotations

import io
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from app.browser.run import BrowserManager, ControlRunEvidence, ScanPageData
from app.config import Settings
from app.gemma.client import (
    GemmaClient,
    GemmaInvalidKeyError,
    GemmaQuotaError,
)
from app.gemma.parse import JudgePayload
from app.main import create_app
from app.models import Control, Plan
from app.store import MemoryStore


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (220, 220, 230)).save(buf, format="PNG")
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
        return ScanPageData(
            url=url,
            page_title="Demo",
            screenshot_bytes=_png_bytes(),
            viewport_width=1280,
            viewport_height=720,
            controls=[Control(id=1, role="button", name="Save", box={"x": 0, "y": 0, "w": 80, "h": 32}, locator="#save")],
            omitted_controls=0,
        )

    async def test_control_once(self, url, control, setup_steps, controls_by_id, *, sample_text="UIAutopsy sample") -> ControlRunEvidence:
        shot = _png_bytes()
        return ControlRunEvidence(control_id=control.id, clicked=True, diffs=["text changed"], before_image=shot, after_image=shot)


class FakeHostGemma(GemmaClient):
    def __init__(self, *, quota_fail: bool = False) -> None:
        super().__init__(api_key="", model="gemma-4-26b-a4b-it")
        self.calls = 0
        self.quota_fail = quota_fail

    @property
    def configured(self) -> bool:
        return True

    async def understand(self, **kwargs):
        self.calls += 1
        if self.quota_fail:
            raise GemmaQuotaError("quota exhausted")
        return [Plan(control_id=c.id, purpose="Save", expected_change="Saved") for c in kwargs["controls"]], []

    async def judge(self, **kwargs):
        self.calls += 1
        if self.quota_fail:
            raise GemmaQuotaError("quota exhausted")
        return JudgePayload(answer="matches", reason="OK")

    async def chat(self, **kwargs) -> str:
        self.calls += 1
        if self.quota_fail:
            raise GemmaQuotaError("quota exhausted")
        return "host reply"


def _make_app(tmp_path: Path, host_gemma: FakeHostGemma):
    cfg = Settings(
        gemini_api_key="",
        gemma_model="gemma-4-26b-a4b-it",
        access_password="good-code-123",
        frontend_origin="http://localhost:3000",
        allow_local=True,
        temp_dir=tmp_path,
    )
    store = MemoryStore(base_dir=tmp_path)
    app = create_app(cfg, browser_manager=FakeBrowser(), gemma_client=host_gemma, store=store)
    return app, store


def test_wrong_code_and_public_health(tmp_path: Path):
    app, _ = _make_app(tmp_path, FakeHostGemma())
    with TestClient(app) as client:
        h = client.get("/health").json()
        assert h["code_enabled"] is True
        assert "code_audits_per_hour_per_ip" not in h
        assert "code_audits_per_day_total" not in h
        assert "good-code-123" not in str(h)

        r = client.post(
            "/scan",
            headers={"X-Access-Code": "wrong"},
            data={"url": "http://localhost:5000", "requirements": ""},
            files={"image": ("d.png", _png_bytes(), "image/png")},
        )
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "wrong_code"


def test_api_allows_repeated_code_audits_and_keeps_busy_and_quota_finished(tmp_path: Path):
    host = FakeHostGemma()
    app, store = _make_app(tmp_path, host)
    with TestClient(app) as client:
        s = client.post(
            "/scan",
            headers={"X-Access-Code": "good-code-123"},
            data={"url": "http://localhost:5000", "requirements": ""},
            files={"image": ("d.png", _png_bytes(), "image/png")},
        )
        assert s.status_code == 200
        scan_id = s.json()["scan_id"]

        # Busy check: occupy slot, verify 503 busy
        assert store.try_acquire_audit_slot("other-run") is True
        busy = client.post(
            "/audits",
            headers={"X-Access-Code": "good-code-123"},
            json={"scan_id": scan_id, "control_ids": [1]},
        )
        assert busy.status_code == 503
        assert busy.json()["error"]["code"] == "busy"
        store.release_audit_slot("other-run")

        # 5 consecutive code audits succeed (no 3/hr/IP or 20/day limit)
        for _ in range(5):
            a = client.post(
                "/audits",
                headers={"X-Access-Code": "good-code-123"},
                json={"scan_id": scan_id, "control_ids": [1]},
            )
            assert a.status_code == 200
            aid = a.json()["audit_id"]
            for _ in range(30):
                if client.get(f"/audits/{aid}", headers={"X-Access-Code": "good-code-123"}).json()["state"] == "done":
                    break
                time.sleep(0.05)

    # Quota finished returns 429 quota_finished on /chat
    q_app, _ = _make_app(tmp_path / "q", FakeHostGemma(quota_fail=True))
    with TestClient(q_app) as client:
        qr = client.post("/chat", headers={"X-Access-Code": "good-code-123"}, data={"message": "hi"})
        assert qr.status_code == 429
        assert qr.json()["error"]["code"] == "quota_finished"


def test_byok_key_isolated_never_stored_and_never_falls_back(tmp_path: Path):
    host = FakeHostGemma()
    app, store = _make_app(tmp_path, host)
    visitor_key = "USER_SECRET_KEY_1234567890"
    other_key = "OTHER_USER_KEY_0987654321"

    class FakeVisitorGemma(GemmaClient):
        def __init__(self, api_key: str, model: str) -> None:
            super().__init__(api_key="", model=model)
            self._seen_key = api_key

        @property
        def configured(self) -> bool:
            return True

        async def understand(self, **kwargs):
            if self._seen_key == other_key:
                raise GemmaInvalidKeyError("rejected by google")
            return [Plan(control_id=c.id, purpose="Byok", expected_change="OK") for c in kwargs["controls"]], []

        async def chat(self, **kwargs) -> str:
            if self._seen_key == other_key:
                raise GemmaInvalidKeyError("rejected by google")
            return "byok ok"

    with patch("app.main.GemmaClient", FakeVisitorGemma):
        with TestClient(app) as client:
            s = client.post(
                "/scan",
                headers={"X-User-Gemma-Key": visitor_key},
                data={"url": "http://localhost:5000", "requirements": ""},
                files={"image": ("d.png", _png_bytes(), "image/png")},
            )
            assert s.status_code == 200
            assert host.calls == 0
            assert visitor_key not in s.text

            scan_id = s.json()["scan_id"]
            saved = store.get_scan(scan_id)
            assert saved is not None
            assert visitor_key not in repr(saved)
            assert saved.owner_hash != ""

            denied = client.post(
                "/audits",
                headers={"X-User-Gemma-Key": other_key},
                json={"scan_id": scan_id, "control_ids": [1]},
            )
            assert denied.status_code == 403
            assert denied.json()["error"]["code"] == "owner_mismatch"

            bad = client.post(
                "/scan",
                headers={"X-User-Gemma-Key": other_key},
                data={"url": "http://localhost:5000", "requirements": ""},
                files={"image": ("d.png", _png_bytes(), "image/png")},
            )
            assert bad.status_code == 401
            assert bad.json()["error"]["code"] == "invalid_key"
            assert host.calls == 0
