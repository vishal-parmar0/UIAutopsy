from __future__ import annotations

import io
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.browser.run import BrowserManager, ScanPageData
from app.config import Settings
from app.gemma.client import GemmaClient
from app.gemma.parse import DesignMismatchError, parse_understand_reply
from app.main import create_app
from app.models import Box, Control
from app.store import MemoryStore


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (180, 190, 210)).save(buf, format="PNG")
    return buf.getvalue()


def _ctrl() -> Control:
    return Control(id=1, role="button", name="Add to Cart", box=Box(x=0, y=0, w=90, h=32), locator="#buy")


class _FakeShopBrowser(BrowserManager):
    def __init__(self) -> None:
        super().__init__(allow_local=True)

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    def is_ready(self) -> bool:
        return True

    async def scan_page(self, url: str, on_progress=None, *, section="full", batch_offset=0) -> ScanPageData:
        return ScanPageData(
            url=url,
            page_title="Online Store",
            screenshot_bytes=_png_bytes(),
            viewport_width=1280,
            viewport_height=720,
            controls=[_ctrl()],
            omitted_controls=0,
        )


class _MismatchGemma(GemmaClient):
    def __init__(self) -> None:
        super().__init__(api_key="", model="gemma-4-26b-a4b-it")

    @property
    def configured(self) -> bool:
        return True

    async def understand(self, **_kwargs):
        raise DesignMismatchError("Uploaded screenshot is a TaskBoard to-do app, but the live URL is an online store.")


def test_parse_understand_raises_on_high_or_medium_mismatch_only() -> None:
    raw_high = '{"design_matches_page":false,"match_confidence":"high","mismatch_reason":"Different app.","plans":[],"missing":[]}'
    with pytest.raises(DesignMismatchError, match="Different app"):
        parse_understand_reply(raw_high, [_ctrl()])

    raw_med = '{"design_matches_page":false,"match_confidence":"medium","mismatch_reason":"Looks unrelated.","plans":[],"missing":[]}'
    with pytest.raises(DesignMismatchError, match="Looks unrelated"):
        parse_understand_reply(raw_med, [_ctrl()])

    raw_low = '{"design_matches_page":false,"match_confidence":"low","mismatch_reason":"Uncertain.","plans":[],"missing":[]}'
    plans, _ = parse_understand_reply(raw_low, [_ctrl()])
    assert len(plans) == 1

    raw_match = '{"design_matches_page":true,"match_confidence":"high","mismatch_reason":"","plans":[],"missing":[]}'
    plans2, _ = parse_understand_reply(raw_match, [_ctrl()])
    assert len(plans2) == 1


@pytest.mark.asyncio
async def test_gemma_understand_does_not_repair_on_mismatch() -> None:
    client = GemmaClient(api_key="fake-key", model="gemma-4-26b-a4b-it")
    calls = 0

    def fake_call(_contents, _max_output_tokens=1024):
        nonlocal calls
        calls += 1
        return '{"design_matches_page":false,"match_confidence":"high","mismatch_reason":"To-do mockup vs shopping site.","plans":[],"missing":[]}'

    with patch.object(client, "_call_sync", side_effect=fake_call):
        with pytest.raises(DesignMismatchError, match="To-do mockup vs shopping site"):
            await client.understand(
                design_image_bytes=_png_bytes(),
                page_screenshot_bytes=_png_bytes(),
                controls=[_ctrl()],
            )

    assert calls == 1


def test_sync_and_async_scan_reject_mismatched_screenshot_and_skip_saving_images(tmp_path: Path) -> None:
    cfg = Settings(
        gemini_api_key="",
        gemma_model="gemma-4-26b-a4b-it",
        access_password="pw",
        frontend_origin="http://localhost:3000",
        allow_local=True,
        temp_dir=tmp_path,
    )
    store = MemoryStore(base_dir=tmp_path)
    app = create_app(cfg, browser_manager=_FakeShopBrowser(), gemma_client=_MismatchGemma(), store=store)
    hdr = {"X-Access-Code": "pw"}

    with TestClient(app) as client:
        r_sync = client.post(
            "/scan",
            headers=hdr,
            data={"url": "http://localhost:5000/shop"},
            files={"image": ("todo-design.png", _png_bytes(), "image/png")},
        )
        assert r_sync.status_code == 422
        assert r_sync.json()["error"]["code"] == "design_mismatch"
        assert "does not match" in r_sync.json()["error"]["message"].lower()

        r_async = client.post(
            "/scans",
            headers=hdr,
            data={"url": "http://localhost:5000/shop"},
            files={"image": ("todo-design.png", _png_bytes(), "image/png")},
        )
        assert r_async.status_code == 200
        scan_id = r_async.json()["scan_id"]

        final = None
        for _ in range(40):
            st = client.get(f"/scans/{scan_id}", headers=hdr).json()
            if st["state"] in {"done", "failed"}:
                final = st
                break
            time.sleep(0.05)

        assert final is not None
        assert final["state"] == "failed"
        assert final["result"] is None
        assert "does not match" in (final["error"] or "").lower()
        assert store.get_scan(scan_id) is None
        # No overlay PNGs saved for the rejected scan.
        assert list(tmp_path.rglob("*.png")) == []
