from __future__ import annotations

import asyncio
import io
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.browser.run import BrowserManager
from app.config import Settings
from app.gemma.client import GemmaClient
from app.main import create_app
from app.models import Plan
from app.store import MemoryStore


def _make_png(color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_tall_html() -> bytes:
    buttons = []
    for i in range(1, 43):
        top_px = 40 + (i - 1) * 76
        buttons.append(f'<button id="btn-{i}" style="position:absolute;left:40px;top:{top_px}px;height:36px;">Action {i}</button>')
    html = f"""<!doctype html>
<html>
  <head><title>Tall Landing</title></head>
  <body style="margin:0;height:3400px;position:relative;">
    {''.join(buttons)}
  </body>
</html>"""
    return html.encode("utf-8")


class _TallServer:
    def __init__(self) -> None:
        html_bytes = _make_tall_html()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(html_bytes)

            def log_message(self, _fmt, *_args):
                return

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_port
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> str:
        self.thread.start()
        return f"http://127.0.0.1:{self.port}/"

    def __exit__(self, *_exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class RecordingGemma:
    configured = True
    model = "gemma-4-26b-a4b-it"

    def __init__(self) -> None:
        self.last_design_count = 0
        self.last_slice_labels: list[str] = []

    async def understand(
        self,
        *,
        design_image_bytes=None,
        design_images_bytes=None,
        page_screenshot_bytes=None,
        page_screenshots=None,
        controls,
        requirements="",
        on_wait=None,
    ):
        self.last_design_count = len(design_images_bytes or ([] if design_image_bytes is None else [design_image_bytes]))
        self.last_slice_labels = [lbl for lbl, _ in (page_screenshots or [])]
        plans = [
            Plan(control_id=c.id, purpose=f"Click {c.name}", expected_change="Updates UI")
            for c in controls
        ]
        return plans, []


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_api_key="dummy-test-key",
        gemma_model="gemma-4-26b-a4b-it",
        access_password="secret",
        frontend_origin="http://localhost:3000",
        allow_local=True,
        port=8000,
        rate_limit_requests=60,
        rate_limit_window_seconds=60,
        temp_dir=tmp_path,
    )


def test_multi_image_slices_and_batch_pagination(tmp_path: Path):
    gemma = RecordingGemma()
    app = create_app(
        settings=_make_settings(tmp_path),
        browser_manager=BrowserManager(allow_local=True),
        gemma_client=gemma,
        store=MemoryStore(base_dir=tmp_path),
    )
    headers = {"X-Access-Code": "secret"}
    pngs = [_make_png((200, 60, 60)), _make_png((60, 200, 60)), _make_png((60, 60, 200))]

    with _TallServer() as url, TestClient(app) as client:
        # Reject > 5 images cleanly
        too_many = [("images", (f"s{i}.png", pngs[0], "image/png")) for i in range(6)]
        r_err = client.post("/scan", headers=headers, data={"url": url}, files=too_many)
        assert r_err.status_code == 422

        # Batch 1 of full tall page with 3 design section images
        files = [("images", (f"sec{i}.png", pngs[i], "image/png")) for i in range(3)]
        r1 = client.post("/scan", headers=headers, data={"url": url, "section": "full", "batch_offset": "0"}, files=files)
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert len(d1["controls"]) == 30
        assert d1["total_available_controls"] == 42
        assert d1["has_more_controls"] is True
        assert d1["omitted_controls"] == 12
        assert [s["label"] for s in d1["slice_images"]] == ["Top", "Middle", "Bottom"]
        assert gemma.last_design_count == 3
        assert gemma.last_slice_labels == ["Top", "Middle", "Bottom"]
        assert d1["controls"][0]["name"] == "Action 1"

        # Batch 2 picks up remaining 12 controls (31..42)
        r2 = client.post("/scan", headers=headers, data={"url": url, "section": "full", "batch_offset": "30"}, files=files)
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert len(d2["controls"]) == 12
        assert d2["batch_offset"] == 30
        assert d2["has_more_controls"] is False
        assert d2["omitted_controls"] == 0
        assert d2["controls"][0]["name"] == "Action 31"
        assert d2["controls"][-1]["name"] == "Action 42"

        # Bottom section focuses only on lower third + captures Bottom slice
        r3 = client.post("/scan", headers=headers, data={"url": url, "section": "bottom", "batch_offset": "0"}, files=files)
        assert r3.status_code == 200, r3.text
        d3 = r3.json()
        assert [s["label"] for s in d3["slice_images"]] == ["Bottom"]
        assert len(d3["controls"]) > 0
        assert all(int(c["name"].split()[-1]) >= 28 for c in d3["controls"])

        # Out-of-range batch_offset resets cleanly to 0 with a warning instead of returning 0 controls (e.g. "17–16/16")
        r4 = client.post("/scan", headers=headers, data={"url": url, "section": "bottom", "batch_offset": "30"}, files=files)
        assert r4.status_code == 200, r4.text
        d4 = r4.json()
        assert d4["batch_offset"] == 0
        assert len(d4["controls"]) == len(d3["controls"])
        assert d4["warning"] and "Showing controls 1–" in d4["warning"]


def test_gemma_client_labels_multiple_designs_and_slices():
    captured_contents: list = []

    class FakeClient(GemmaClient):
        async def _generate_with_retry(self, contents, *, max_output_tokens=1024, on_wait=None):
            captured_contents.extend(contents)
            return '{"plans":[{"control_id":1,"purpose":"Open","expected_change":"Opens"}],"missing":[]}'

    client = FakeClient(api_key="dummy-key", model="gemma-4-26b-a4b-it")
    from app.models import Box, Control

    controls = [Control(id=1, role="button", name="Go", box=Box(x=0, y=0, w=50, h=30), locator="#go")]
    plans, missing = asyncio.run(
        client.understand(
            design_images_bytes=[_make_png((255, 0, 0)), _make_png((0, 0, 255))],
            page_screenshots=[("Top", _make_png((10, 10, 10))), ("Bottom", _make_png((20, 20, 20)))],
            controls=controls,
        )
    )
    assert len(plans) == 1 and missing == []
    text_parts = [c for c in captured_contents if isinstance(c, str)]
    assert any("Design reference image 1 of 2" in t for t in text_parts)
    assert any("Design reference image 2 of 2" in t for t in text_parts)
    assert any("Live page screenshot slice 1 of 2 — Top" in t for t in text_parts)
    assert any("Live page screenshot slice 2 of 2 — Bottom" in t for t in text_parts)
