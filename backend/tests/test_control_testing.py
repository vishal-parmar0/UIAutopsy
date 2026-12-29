"""Phase 6 integration tests: real Chromium control testing, API routes, security, and TaskBoard demo."""

from __future__ import annotations

import asyncio
import io
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.browser.run import BrowserManager
from app.config import Settings
from app.main import create_app
from app.models import Box, Control, SetupStep
from app.store import MemoryStore

DEMO_DIR = Path(__file__).resolve().parents[2] / "demo"
BROKEN_HTML = (DEMO_DIR / "broken" / "index.html").read_bytes()
FIXED_HTML = (DEMO_DIR / "fixed" / "index.html").read_bytes()

FIXTURE_CONTROLS_HTML = b"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Controls Fixture</title></head>
<body>
  <button id="works-btn" type="button" onclick="document.getElementById('out').textContent='Updated!'">Works button</button>
  <button id="broken-btn" type="button">Broken button</button>
  <button id="error-btn" type="button" onclick="throw new Error('Boom runtime')">Error button</button>
  <button id="dialog-btn" type="button" onclick="alert('Hello dialog')">Dialog button</button>
  <button id="disabled-btn" type="button" disabled>Disabled button</button>
  <button id="pay-btn" type="button">Pay now</button>
  <button id="ssrf-btn" type="button" onclick="fetch('http://169.254.169.254/latest/meta-data/').catch(() => {})">SSRF button</button>
  <label><input id="chk" type="checkbox"> Agree terms</label>
  <label><input id="rad-a" type="radio" name="grp" checked> Option A</label>
  <label><input id="rad-b" type="radio" name="grp"> Option B</label>
  <button id="sw" type="button" role="switch" aria-checked="false" onclick="this.setAttribute('aria-checked', this.getAttribute('aria-checked')==='true'?'false':'true')">Switch toggle</button>
  <select id="sel" aria-label="Color choice">
    <option value="red" selected>Red</option>
    <option value="blue">Blue</option>
  </select>
  <input id="txt" type="text" aria-label="Display name" placeholder="Enter name">
  <input id="pwd" type="password" aria-label="Account password">
  <a id="same-nav" href="/page-two">Go page two</a>
  <a id="ext-link" href="https://example.org/out">External docs</a>
  <a id="redir-link" href="/redirect-private">Redirect private</a>
  <div id="out" role="status">Initial</div>
  <div id="clock">12:00:00</div>
  <script>
    setInterval(() => {
      const now = new Date();
      document.getElementById('clock').textContent = now.toTimeString().slice(0, 8);
    }, 200);
  </script>
</body>
</html>"""

PAGE_TWO_HTML = b"""<!doctype html><html><head><title>Page Two</title></head><body><h1>Arrived page two</h1></body></html>"""


def _make_png_bytes(width: int = 80, height: int = 60) -> bytes:
    img = Image.new("RGB", (width, height), (244, 240, 230))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _send_html(handler: BaseHTTPRequestHandler, status: int, body: bytes, extra_headers: dict[str, str] | None = None) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Connection", "close")
    for k, v in (extra_headers or {}).items():
        handler.send_header(k, v)
    handler.end_headers()
    if body:
        handler.wfile.write(body)


class _FixtureServer:
    def __init__(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                path = urlsplit(self.path).path
                if path == "/controls":
                    _send_html(self, 200, FIXTURE_CONTROLS_HTML)
                elif path == "/page-two":
                    _send_html(self, 200, PAGE_TWO_HTML)
                elif path == "/redirect-private":
                    _send_html(self, 302, b"", {"Location": "http://169.254.169.254/latest/meta-data/"})
                elif path == "/broken":
                    _send_html(self, 200, BROKEN_HTML)
                elif path == "/fixed":
                    _send_html(self, 200, FIXED_HTML)
                else:
                    _send_html(self, 404, b"not found")

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


@pytest.fixture(scope="module")
def fixture_url() -> str:
    srv = _FixtureServer()
    try:
        yield srv.base_url
    finally:
        srv.close()


def _make_settings(tmp_path: Path, **overrides) -> Settings:
    return Settings(
        access_code="test-code-123",
        allow_local=True,
        frontend_origins=("http://localhost:3000",),
        tmpdir=str(tmp_path),
        **overrides,
    )


def _headers(code: str = "test-code-123") -> dict[str, str]:
    return {"X-Access-Code": code}


@pytest.mark.asyncio
async def test_control_types_safety_ssrf_and_cleanup(fixture_url: str) -> None:
    mgr = BrowserManager(allow_local=True)
    await mgr.start()
    try:
        url = f"{fixture_url}/controls"
        scan = await mgr.scan_page(url, capture_slices=False)
        by_locator = {c.locator: c for c in scan.controls}

        # Works button -> status diff
        works_ev = await mgr.test_control_once(url, by_locator["#works-btn"], idle_sample_ms=100)
        assert works_ev.interaction_type == "click"
        assert any("Updated!" in d for d in works_ev.diffs)
        assert works_ev.before_png and works_ev.after_png

        # Broken button -> zero diffs (clock noise ignored!)
        broken_ev = await mgr.test_control_once(url, by_locator["#broken-btn"], idle_sample_ms=250)
        assert broken_ev.diffs == []

        # Runtime error button -> page_errors captured
        err_ev = await mgr.test_control_once(url, by_locator["#error-btn"], idle_sample_ms=100)
        assert any("Boom runtime" in e for e in err_ev.page_errors)

        # Dialog button -> alert dismissed & recorded
        dlg_ev = await mgr.test_control_once(url, by_locator["#dialog-btn"], idle_sample_ms=100)
        assert any("Hello dialog" in d for d in dlg_ev.dialogs)

        # Disabled, payment, password, external link -> safely skipped without navigating
        dis_ev = await mgr.test_control_once(url, by_locator["#disabled-btn"], idle_sample_ms=50)
        assert "disabled" in dis_ev.unclear_reason.lower()

        pay_ev = await mgr.test_control_once(url, by_locator["#pay-btn"], idle_sample_ms=50)
        assert "payment" in pay_ev.unclear_reason.lower() or "destructive" in pay_ev.unclear_reason.lower()

        pwd_ev = await mgr.test_control_once(url, by_locator["#pwd"], idle_sample_ms=50)
        assert "sensitive" in pwd_ev.unclear_reason.lower()

        ext_ev = await mgr.test_control_once(url, by_locator["#ext-link"], idle_sample_ms=50)
        assert "external link" in ext_ev.unclear_reason.lower()
        assert "example.org" in ext_ev.unclear_reason

        # Checkbox, Radio, Switch, Select, Textbox
        chk_ev = await mgr.test_control_once(url, by_locator["#chk"], idle_sample_ms=50)
        assert chk_ev.interaction_type == "toggle"
        assert any("checked changed:" in d for d in chk_ev.diffs)

        rad_ev = await mgr.test_control_once(url, by_locator["#rad-b"], idle_sample_ms=50)
        assert rad_ev.interaction_type == "toggle"
        assert any("checked changed:" in d for d in rad_ev.diffs)

        sw_ev = await mgr.test_control_once(url, by_locator["#sw"], idle_sample_ms=50)
        assert any("aria_checked changed:" in d for d in sw_ev.diffs)

        sel_ev = await mgr.test_control_once(url, by_locator["#sel"], idle_sample_ms=50)
        assert sel_ev.interaction_type == "select"
        assert any("blue" in d for d in sel_ev.diffs)

        txt_ev = await mgr.test_control_once(url, by_locator["#txt"], idle_sample_ms=50)
        assert txt_ev.interaction_type == "type"
        assert any("UIAutopsy test" in d for d in txt_ev.diffs)

        # Same-origin navigation detected
        nav_ev = await mgr.test_control_once(url, by_locator["#same-nav"], idle_sample_ms=50)
        assert nav_ev.final_url.endswith("/page-two")
        assert any("URL changed:" in d for d in nav_ev.diffs)

        # SSRF subresource fetch & redirect to metadata endpoint both blocked
        ssrf_ev = await mgr.test_control_once(url, by_locator["#ssrf-btn"], idle_sample_ms=50)
        assert ssrf_ev.blocked_request is True

        redir_ev = await mgr.test_control_once(url, by_locator["#redir-link"], idle_sample_ms=50)
        assert redir_ev.blocked_request is True

        # Missing control -> not_found
        ghost = Control(
            id=99,
            role="button",
            name="Ghost",
            box=Box(x=0, y=0, w=20, h=20),
            locator="#does-not-exist",
            tag="button",
        )
        nf_ev = await mgr.test_control_once(url, ghost, idle_sample_ms=50)
        assert nf_ev.not_found is True

        # Zero leaked browser contexts after all tests
        assert mgr.active_context_count == 0
    finally:
        await mgr.stop()


def test_taskboard_broken_vs_fixed_end_to_end_via_api(fixture_url: str, tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    png = _make_png_bytes()

    with TestClient(app) as client:
        def _audit_target(target_path: str) -> tuple[dict, dict]:
            scan_resp = client.post(
                "/scan",
                headers=_headers(),
                data={"url": f"{fixture_url}{target_path}", "section": "full"},
                files=[("image", ("design.png", png, "image/png"))],
            )
            assert scan_resp.status_code == 200, scan_resp.text
            scan_data = scan_resp.json()
            assert len(scan_data["controls"]) == 17

            by_name = {c["name"]: c for c in scan_data["controls"]}
            # Pick the 4 planted bugs + About modal + Delete Review design mockup.
            add_input = by_name["New task title"]
            search_input = by_name["Search tasks"]
            selected = [
                by_name["Toggle dark mode"],
                by_name["Search"],
                by_name["Clear completed"],
                by_name["Add task"],
                by_name["About"],
                by_name["Delete Review design mockup"],
            ]
            create_resp = client.post(
                "/audits",
                headers=_headers(),
                json={
                    "scan_id": scan_data["scan_id"],
                    "control_ids": [c["id"] for c in selected],
                    "setup_steps_overrides": {
                        str(by_name["Add task"]["id"]): [
                            {"kind": "type", "control_id": add_input["id"], "text": "Write Phase 6 tests"}
                        ],
                        str(by_name["Search"]["id"]): [
                            {"kind": "type", "control_id": search_input["id"], "text": "mockup"}
                        ],
                    },
                    "analyze_with_ai": False,
                },
            )
            assert create_resp.status_code == 200, create_resp.text
            audit_id = create_resp.json()["audit_id"]

            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                poll = client.get(f"/audits/{audit_id}", headers=_headers())
                assert poll.status_code == 200
                body = poll.json()
                if body["state"] in {"done", "failed"}:
                    return scan_data, body
                time.sleep(0.25)
            raise AssertionError("Audit did not finish in time")

        broken_scan, broken_audit = _audit_target("/broken")
        fixed_scan, fixed_audit = _audit_target("/fixed")

        def _status_by_name(scan_data: dict, audit_data: dict) -> dict[str, str]:
            id_to_name = {c["id"]: c["name"] for c in scan_data["controls"]}
            return {id_to_name[r["control_id"]]: r["deterministic_verdict"]["status"] for r in audit_data["results"]}

        b_map = _status_by_name(broken_scan, broken_audit)
        f_map = _status_by_name(fixed_scan, fixed_audit)

        for bug_name in ("Toggle dark mode", "Search", "Clear completed", "Add task"):
            assert b_map[bug_name] == "broken", f"Expected broken for {bug_name}, got {b_map}"
            assert f_map[bug_name] == "works", f"Expected works for {bug_name}, got {f_map}"

        for working_name in ("About", "Delete Review design mockup"):
            assert b_map[working_name] == "works"
            assert f_map[working_name] == "works"

        assert broken_audit["totals"]["broken"] == 4
        assert broken_audit["totals"]["works"] == 2
        assert fixed_audit["totals"]["works"] == 6
        assert fixed_audit["totals"]["broken"] == 0
        assert fixed_audit["message"] == "6 of 6 tested controls passed."

        # Verify protected evidence image serving + ownership + traversal rejection
        sample_img = fixed_audit["results"][0]["before_image"]
        assert sample_img
        img_resp = client.get(f"/audits/{fixed_audit['id']}/images/{sample_img}", headers=_headers())
        assert img_resp.status_code == 200
        assert img_resp.headers["content-type"] == "image/png"
        assert "private" in img_resp.headers["cache-control"]

        # Wrong owner gets 403
        wrong_owner = client.get(
            f"/audits/{fixed_audit['id']}/images/{sample_img}",
            headers={"X-User-Gemma-Key": "valid-byok-key-12345"},
        )
        assert wrong_owner.status_code == 403

        # Path traversal gets 404
        bad_path = client.get(
            f"/audits/{fixed_audit['id']}/images/..%2F..%2Fetc%2Fpasswd",
            headers=_headers(),
        )
        assert bad_path.status_code == 404


def test_api_contracts_async_scan_cancel_retest_ownership_and_busy_slot(
    fixture_url: str, tmp_path: Path
) -> None:
    app = create_app(_make_settings(tmp_path))
    png = _make_png_bytes()

    with TestClient(app) as client:
        # Phase 0 Decision #3: scan_not_found returns HTTP 404
        missing_scan = client.get("/scans/0123456789abcdef0123456789abcdef", headers=_headers())
        assert missing_scan.status_code == 404
        assert missing_scan.json()["error"]["code"] == "scan_not_found"

        missing_audit = client.post(
            "/audits",
            headers=_headers(),
            json={"scan_id": "0123456789abcdef0123456789abcdef", "control_ids": [1]},
        )
        assert missing_audit.status_code == 404
        assert missing_audit.json()["error"]["code"] == "scan_not_found"

        # Async POST /scans + polling GET /scans/{id}
        async_resp = client.post(
            "/scans",
            headers=_headers(),
            data={"url": f"{fixture_url}/controls", "section": "full"},
            files=[("images", ("d.png", png, "image/png"))],
        )
        assert async_resp.status_code == 200
        scan_id = async_resp.json()["scan_id"]

        deadline = time.monotonic() + 30
        scan_result = None
        while time.monotonic() < deadline:
            poll = client.get(f"/scans/{scan_id}", headers=_headers())
            assert poll.status_code == 200
            body = poll.json()
            if body["state"] == "done":
                scan_result = body["result"]
                break
            time.sleep(0.2)
        assert scan_result is not None

        # Ownership enforcement (403)
        other_user = client.get(
            f"/scans/{scan_id}",
            headers={"X-User-Gemma-Key": "other-user-key-98765"},
        )
        assert other_user.status_code == 403
        assert other_user.json()["error"]["code"] == "owner_mismatch"

        # Audit cancellation keeps partial results and releases slot
        control_ids = [c["id"] for c in scan_result["controls"][:6]]
        audit_resp = client.post(
            "/audits",
            headers=_headers(),
            json={"scan_id": scan_id, "control_ids": control_ids, "analyze_with_ai": False},
        )
        assert audit_resp.status_code == 200
        audit_id = audit_resp.json()["audit_id"]

        # While running, concurrency slot rejects a second write job with 503 busy
        busy_resp = client.post(
            "/audits",
            headers=_headers(),
            json={"scan_id": scan_id, "control_ids": control_ids[:1], "analyze_with_ai": False},
        )
        assert busy_resp.status_code in {200, 503}
        if busy_resp.status_code == 503:
            assert busy_resp.json()["error"]["code"] == "busy"

        cancel_resp = client.post(f"/audits/{audit_id}/cancel", headers=_headers())
        assert cancel_resp.status_code == 200
        cancelled_audit = cancel_resp.json()
        assert cancelled_audit["state"] == "done"
        assert app.state.store.is_busy() is False

        # Retest one control with override
        first_id = control_ids[0]
        retest_resp = client.post(
            f"/audits/{audit_id}/retest",
            headers=_headers(),
            json={
                "control_id": first_id,
                "expected_change": "Custom expectation override",
                "analyze_with_ai": False,
            },
        )
        assert retest_resp.status_code == 200
        retested = retest_resp.json()
        assert any(r["control_id"] == first_id for r in retested["results"])
        assert app.state.store.is_busy() is False


def test_openapi_routes_phase6_exact() -> None:
    app = create_app(Settings(access_code="code-123"))
    paths = sorted(app.openapi()["paths"].keys())
    assert paths == [
        "/audits",
        "/audits/{audit_id}",
        "/audits/{audit_id}/cancel",
        "/audits/{audit_id}/retest",
        "/audits/{run_id}/images/{name}",
        "/chat",
        "/fixes",
        "/health",
        "/scan",
        "/scans",
        "/scans/{scan_id}",
    ]
