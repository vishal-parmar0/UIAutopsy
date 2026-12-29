from __future__ import annotations

import http.server
import io
import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app


DEAD_CONTROLS_FIXTURE_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8" /><title>Test Fixture</title></head>
<body>
  <button type="button" id="theme-toggle">Dark mode</button>
  <button type="button" id="clear-completed-btn">Clear completed</button>
  <input type="search" id="search-input" placeholder="Search tasks..." />
  <button type="button" id="search-btn">Search</button>
  <button type="button" id="working-btn">Open info</button>
  <p id="status">Ready</p>
  <script>
    document.getElementById("working-btn").addEventListener("click", () => {
      document.getElementById("status").textContent = "Opened info";
    });
  </script>
</body>
</html>
"""


def _make_png_bytes(size: tuple[int, int] = (40, 40)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (37, 99, 235)).save(buf, format="PNG")
    return buf.getvalue()


def _start_fixture_server(serve_dir: Path):
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(serve_dir), **kwargs)

        def log_message(self, format, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def test_api_auth_validation_and_path_traversal(tmp_path: Path) -> None:
    cfg = Settings(
        gemini_api_key="",
        gemma_model="gemma-4-26b-a4b-it",
        access_password="test-password",
        frontend_origin="http://localhost:3000",
        allow_local=False,
        temp_dir=tmp_path,
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["gemma_model"] == "gemma-4-26b-a4b-it"
        assert "test-password" not in r.text

        r_unauth = client.post(
            "/scan",
            data={"url": "https://example.com"},
            files={"image": ("d.png", _make_png_bytes(), "image/png")},
        )
        assert r_unauth.status_code == 401
        assert r_unauth.json()["error"]["code"] == "wrong_code"

        headers = {"X-Access-Password": "test-password"}

        r_local = client.post(
            "/scan",
            headers=headers,
            data={"url": "http://127.0.0.1:3000/app"},
            files={"image": ("d.png", _make_png_bytes(), "image/png")},
        )
        assert r_local.status_code == 400
        assert r_local.json()["error"]["code"] == "bad_url"

        r_bad_img = client.post(
            "/scan",
            headers=headers,
            data={"url": "https://example.com"},
            files={"image": ("d.txt", b"not an image", "text/plain")},
        )
        assert r_bad_img.status_code == 422

        r_big = client.post(
            "/scan",
            headers=headers,
            data={"url": "https://example.com"},
            files={"image": ("big.png", b"x" * (5 * 1024 * 1024 + 10), "image/png")},
        )
        assert r_big.status_code == 413

        r_req = client.post(
            "/scan",
            headers=headers,
            data={"url": "https://example.com", "requirements": "a" * 2001},
            files={"image": ("d.png", _make_png_bytes(), "image/png")},
        )
        assert r_req.status_code == 422

        r_trav = client.get("/audits/0123456789abcdef0123456789abcdef/images/..%2Fsecret.png", headers=headers)
        assert r_trav.status_code == 404


def test_code_only_dead_button_detection_with_chromium(tmp_path: Path) -> None:
    fixture_dir = tmp_path / "fixture"
    fixture_dir.mkdir()
    (fixture_dir / "index.html").write_text(DEAD_CONTROLS_FIXTURE_HTML, encoding="utf-8")

    server, base_url = _start_fixture_server(fixture_dir)
    try:
        cfg = Settings(
            gemini_api_key="",
            gemma_model="gemma-4-26b-a4b-it",
            access_password="pw",
            frontend_origin="http://localhost:3000",
            allow_local=True,
            temp_dir=tmp_path / "runs",
        )
        app = create_app(cfg)
        headers = {"X-Access-Password": "pw"}
        with TestClient(app) as client:
            health = client.get("/health?probe=1")
            assert health.status_code == 200
            assert health.json()["browser_ready"] is True
            assert health.json()["screenshot_ok"] is True

            scan_resp = client.post(
                "/scan",
                headers=headers,
                data={"url": f"{base_url}/index.html"},
                files={"image": ("design.png", _make_png_bytes(), "image/png")},
            )
            assert scan_resp.status_code == 200, scan_resp.text
            scan = scan_resp.json()
            assert len(scan["controls"]) == 5

            target_names = {"Dark mode", "Clear completed", "Search"}
            selected_ids = [c["id"] for c in scan["controls"] if c["name"] in target_names]
            assert len(selected_ids) == 3

            audit_resp = client.post(
                "/audits",
                headers=headers,
                json={"scan_id": scan["scan_id"], "control_ids": selected_ids},
            )
            assert audit_resp.status_code == 200
            audit_id = audit_resp.json()["audit_id"]

            audit = None
            for _ in range(40):
                polled = client.get(f"/audits/{audit_id}", headers=headers)
                assert polled.status_code == 200
                audit = polled.json()
                if audit["state"] in {"done", "failed"}:
                    break
                time.sleep(0.5)

            assert audit is not None and audit["state"] == "done"
            assert audit["totals"]["broken"] == 3
            for res in audit["results"]:
                assert res["status"] == "broken"
                assert res["decided_by"] == "code"
                assert res["tries"] == 2
                assert res["before_image"] and res["after_image"]
                img = client.get(f"/audits/{audit_id}/images/{res['before_image']}", headers=headers)
                assert img.status_code == 200
                assert img.headers["content-type"] == "image/png"
    finally:
        server.shutdown()


def test_scan_waits_for_delayed_client_rendered_controls(tmp_path: Path) -> None:
    delayed_html = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8" /><title>Delayed App</title></head>
<body>
  <div id="root"></div>
  <script>
    setTimeout(() => {
      document.getElementById("root").innerHTML = '<button id="go-btn">Continue</button><a href="/about">About</a>';
    }, 2200);
  </script>
</body>
</html>
"""
    fixture_dir = tmp_path / "delayed"
    fixture_dir.mkdir()
    (fixture_dir / "index.html").write_text(delayed_html, encoding="utf-8")
    server, base_url = _start_fixture_server(fixture_dir)
    try:
        cfg = Settings(
            gemini_api_key="",
            gemma_model="gemma-4-26b-a4b-it",
            access_password="pw",
            frontend_origin="http://localhost:3000",
            allow_local=True,
            temp_dir=tmp_path / "runs",
        )
        app = create_app(cfg)
        with TestClient(app) as client:
            r = client.post(
                "/scan",
                headers={"X-Access-Password": "pw"},
                data={"url": f"{base_url}/index.html"},
                files={"image": ("design.png", _make_png_bytes(), "image/png")},
            )
            assert r.status_code == 200, r.text
            data = r.json()
            names = [c["name"] for c in data["controls"]]
            assert "Continue" in names and "About" in names
    finally:
        server.shutdown()
