"""Phase 4 real-Chromium tests for BrowserManager lifecycle, SSRF guards, nav, and health probe."""

from __future__ import annotations

import asyncio
import socket
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

import app.browser.run as browser_run
from app.browser.run import (
    VIEWPORT,
    BrowserClosedError,
    BrowserError,
    BrowserManager,
    BrowserNavigationError,
    BrowserTimeoutError,
    BrowserUnavailableError,
)
from app.config import Settings
from app.main import create_app


def _find_closed_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def local_server() -> Iterator[tuple[int, dict[str, int]]]:
    """Controlled local HTTP fixture server with redirect, slow, subresource, and polling routes."""
    hits: dict[str, int] = {}
    hits_lock = threading.Lock()

    class FixtureHandler(BaseHTTPRequestHandler):
        def _record(self, key: str) -> None:
            with hits_lock:
                hits[key] = hits.get(key, 0) + 1

        def _send(self, code: int, body: bytes, content_type: str = "text/html") -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            port = self.server.server_address[1]
            self._record(self.path)

            if self.path == "/ok":
                body = (
                    b"<!doctype html><html><head><title>Fixture OK</title></head>"
                    b"<body><h1>Hello</h1><div id='client'></div>"
                    b"<script>setTimeout(()=>{document.getElementById('client').textContent='rendered';},40);</script>"
                    b"</body></html>"
                )
                self._send(200, body)
                return

            if self.path == "/subresource-blocked":
                body = (
                    b"<!doctype html><html><head><title>Subresource Test</title></head>"
                    b"<body><h1>Sub</h1>"
                    b"<script>"
                    b"window.__subResult = 'pending';"
                    b"fetch('http://169.254.169.254/latest/meta-data/')"
                    b"  .then(()=>{window.__subResult='allowed';})"
                    b"  .catch(()=>{window.__subResult='blocked';});"
                    b"</script></body></html>"
                )
                self._send(200, body)
                return

            if self.path == "/redirect-metadata":
                self.send_response(302)
                self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "close")
                self.end_headers()
                return

            if self.path == "/redirect-hop1":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{port}/redirect-metadata")
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "close")
                self.end_headers()
                return

            if self.path == "/redirect-ok":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{port}/ok")
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "close")
                self.end_headers()
                return

            if self.path == "/redirect-sub":
                body = (
                    b"<!doctype html><html><body>"
                    b"<script>"
                    b"window.__redirSub = 'pending';"
                    b"fetch('/redirect-metadata').then(()=>{window.__redirSub='allowed';}).catch(()=>{window.__redirSub='blocked';});"
                    b"</script></body></html>"
                )
                self._send(200, body)
                return

            if self.path == "/slow":
                time.sleep(2.0)
                self._send(200, b"<html><body>Slow done</body></html>")
                return

            if self.path == "/polling":
                body = (
                    b"<!doctype html><html><head><title>Polling</title></head>"
                    b"<body><h1>Live</h1><script>"
                    b"function poll(){ fetch('/poll-tick').catch(()=>{}); setTimeout(poll, 120); }"
                    b"poll();"
                    b"</script></body></html>"
                )
                self._send(200, body)
                return

            if self.path == "/poll-tick":
                time.sleep(0.3)
                self._send(200, b"tick", "text/plain")
                return

            self._send(404, b"not found", "text/plain")

        def log_message(self, _format: str, *_args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield port, hits
    finally:
        server.shutdown()
        server.server_close()


async def test_lifecycle_idempotent_start_stop() -> None:
    manager = BrowserManager(allow_local=False)
    assert manager.is_ready is False
    assert manager.active_context_count == 0

    await manager.start()
    assert manager.is_ready is True
    first_browser = manager._browser

    # Repeated start must reuse the exact same Chromium instance.
    await manager.start()
    assert manager._browser is first_browser
    assert manager.is_ready is True

    # Opening an isolated context works, blocks service workers, and stop closes it cleanly.
    ctx, _guard = await manager._new_safe_context()
    assert manager.active_context_count == 1
    assert ctx.service_workers == []

    await manager.stop()
    assert manager.is_ready is False
    assert manager.active_context_count == 0

    # Repeated stop is safe and idempotent.
    await manager.stop()
    assert manager.is_ready is False


async def test_startup_failure_leaves_no_partial_handles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stopped = {"called": False}

    class BrokenChromium:
        async def launch(self, **_kwargs: object) -> object:
            raise RuntimeError("simulated launch error")

    class BrokenPW:
        chromium = BrokenChromium()

        async def stop(self) -> None:
            stopped["called"] = True

    class BrokenFactory:
        async def start(self) -> BrokenPW:
            return BrokenPW()

    monkeypatch.setattr(browser_run, "async_playwright", lambda: BrokenFactory())

    manager = BrowserManager(allow_local=False)
    with pytest.raises(BrowserUnavailableError):
        await manager.start()

    assert manager.is_ready is False
    assert manager._browser is None
    assert manager._playwright is None
    assert stopped["called"] is True


def test_health_endpoint_and_real_probe() -> None:
    browser = BrowserManager(allow_local=False)
    app = create_app(settings=Settings(), browser=browser)

    with TestClient(app) as client:
        default_res = client.get("/health")
        assert default_res.status_code == 200
        assert default_res.json()["browser_ready"] is True
        assert default_res.json()["screenshot_ok"] is None

        probe_res = client.get("/health?probe=true")
        assert probe_res.status_code == 200
        assert probe_res.json()["browser_ready"] is True
        assert probe_res.json()["screenshot_ok"] is True
        assert browser.active_context_count == 0

    assert browser.is_ready is False


def test_health_probe_failure_and_incomplete_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingStartBrowser(BrowserManager):
        async def start(self) -> None:
            raise BrowserUnavailableError("simulated startup failure")

    app_down = create_app(settings=Settings(), browser=FailingStartBrowser())
    with TestClient(app_down) as client:
        default_res = client.get("/health")
        assert default_res.status_code == 200
        assert default_res.json()["browser_ready"] is False

        probe_res = client.get("/health?probe=true")
        assert probe_res.status_code == 503
        assert probe_res.json()["error"]["code"] == "browser_unavailable"

    class FailingProbeBrowser(BrowserManager):
        async def take_health_screenshot(self) -> bytes:
            raise BrowserError("browser_probe_failed", "Browser screenshot probe failed.")

    app_probe_fail = create_app(settings=Settings(), browser=FailingProbeBrowser())
    with TestClient(app_probe_fail) as client:
        probe_fail = client.get("/health?probe=true")
        assert probe_fail.status_code == 503
        assert probe_fail.json()["error"]["code"] == "browser_probe_failed"
        assert "Traceback" not in probe_fail.text


async def test_safe_context_isolation_viewport_and_cleanup(
    local_server: tuple[int, dict[str, int]],
) -> None:
    port, _hits = local_server
    manager = BrowserManager(allow_local=True)
    await manager.start()
    try:
        # Context 1 writes localStorage and checks viewport.
        async with manager.safe_context() as (ctx1, guard1):
            page1 = await ctx1.new_page()
            assert page1.viewport_size == VIEWPORT
            res = await manager.navigate_to(
                page1, f"http://127.0.0.1:{port}/ok", guard=guard1
            )
            assert res.status == 200
            assert res.title == "Fixture OK"
            await page1.evaluate("() => localStorage.setItem('leak_check', 'secret')")
            assert await page1.locator("#client").inner_text() == "rendered"
        assert manager.active_context_count == 0

        # Context 2 must have empty isolated storage.
        async with manager.safe_context() as (ctx2, guard2):
            page2 = await ctx2.new_page()
            await manager.navigate_to(page2, f"http://127.0.0.1:{port}/ok", guard=guard2)
            assert await page2.evaluate("() => localStorage.getItem('leak_check')") is None
        assert manager.active_context_count == 0

        # Context closes cleanly when navigation raises.
        with pytest.raises(BrowserNavigationError):
            async with manager.safe_context() as (ctx3, guard3):
                page3 = await ctx3.new_page()
                await manager.navigate_to(
                    page3, "http://169.254.169.254/latest/meta-data/", guard=guard3
                )
        assert manager.active_context_count == 0

        # Context closes cleanly when screenshot capture fails.
        async def _boom_context() -> None:
            async with manager.safe_context() as (ctx4, _guard4):
                page4 = await ctx4.new_page()
                await page4.set_content("<h1>x</h1>")
                await page4.close()
                await page4.screenshot()

        with pytest.raises(Exception):
            await _boom_context()
        assert manager.active_context_count == 0
    finally:
        await manager.stop()


async def test_ssrf_blocks_loopback_metadata_redirects_subresources_and_schemes(
    local_server: tuple[int, dict[str, int]],
) -> None:
    port, hits = local_server
    before_ok_hits = hits.get("/ok", 0)

    # 1. Production mode (allow_local=False): loopback must never hit the local server.
    strict_manager = BrowserManager(allow_local=False)
    await strict_manager.start()
    try:
        async with strict_manager.safe_context() as (ctx, guard):
            page = await ctx.new_page()
            with pytest.raises(BrowserNavigationError) as exc_info:
                await strict_manager.navigate_to(
                    page, f"http://127.0.0.1:{port}/ok", guard=guard
                )
            assert exc_info.value.code == "bad_url"

            # Direct goto bypassing navigate_to must still be stopped by context.route().
            with pytest.raises(Exception):
                await page.goto(f"http://127.0.0.1:{port}/ok", timeout=5000)
            assert guard.blocked_count >= 1
            assert hits.get("/ok", 0) == before_ok_hits

            # Unsupported scheme rejected.
            with pytest.raises(Exception):
                await page.goto("ftp://example.com/resource", timeout=5000)
    finally:
        await strict_manager.stop()

    # 2. Local mode (allow_local=True): metadata, 302 redirects, multi-hop redirects,
    #    and blocked subresources must still be aborted with blockedbyclient.
    local_manager = BrowserManager(allow_local=True)
    await local_manager.start()
    try:
        async with local_manager.safe_context() as (ctx, guard):
            page = await ctx.new_page()

            # Valid local redirect works and reports final validated URL.
            ok_redir = await local_manager.navigate_to(
                page, f"http://127.0.0.1:{port}/redirect-ok", guard=guard
            )
            assert ok_redir.status == 200
            assert ok_redir.final_url == f"http://127.0.0.1:{port}/ok"

            # Direct redirect to cloud metadata blocked.
            with pytest.raises(BrowserNavigationError) as redir_exc:
                await local_manager.navigate_to(
                    page, f"http://127.0.0.1:{port}/redirect-metadata", guard=guard
                )
            assert redir_exc.value.code == "bad_url"
            assert "redirect_blocked" in guard.blocked_reasons

            # Multi-hop redirect ending at cloud metadata blocked.
            with pytest.raises(BrowserNavigationError):
                await local_manager.navigate_to(
                    page, f"http://127.0.0.1:{port}/redirect-hop1", guard=guard
                )

            # Subresource request to cloud metadata blocked while main page loads (fresh page).
            sub_page = await ctx.new_page()
            before_sub = guard.blocked_count
            await local_manager.navigate_to(
                sub_page, f"http://127.0.0.1:{port}/subresource-blocked", guard=guard
            )
            await sub_page.wait_for_function("() => window.__subResult !== 'pending'", timeout=5000)
            assert await sub_page.evaluate("() => window.__subResult") == "blocked"
            assert guard.blocked_count > before_sub
            await sub_page.close()

            # Subresource redirect to cloud metadata blocked (fresh page).
            redir_sub_page = await ctx.new_page()
            before_redir_sub = guard.blocked_count
            await local_manager.navigate_to(
                redir_sub_page, f"http://127.0.0.1:{port}/redirect-sub", guard=guard
            )
            await redir_sub_page.wait_for_function(
                "() => window.__redirSub !== 'pending'", timeout=5000
            )
            assert await redir_sub_page.evaluate("() => window.__redirSub") == "blocked"
            assert guard.blocked_count > before_redir_sub
            await redir_sub_page.close()
    finally:
        await local_manager.stop()


async def test_route_handler_allows_permitted_public_destination() -> None:
    """Verify permitted public IP passes SSRF check and invokes route.fetch (not blocked)."""
    calls: dict[str, object] = {"aborted": False, "fetched": False}

    class _FakeRequest:
        url = "https://public.example.test/page"
        method = "GET"
        headers: dict[str, str] = {}
        post_data_buffer = None

        def is_navigation_request(self) -> bool:
            return True

    class _FakeResponse:
        status = 200
        headers: dict[str, str] = {"content-type": "text/html"}

        async def dispose(self) -> None:
            return None

    class _FakeRoute:
        request = _FakeRequest()

        async def abort(self, _code: str) -> None:
            calls["aborted"] = True

        async def continue_(self) -> None:
            return None

        async def fetch(self, **_kwargs: object) -> _FakeResponse:
            calls["fetched"] = True
            return _FakeResponse()

        async def fulfill(self, **_kwargs: object) -> None:
            return None

    manager = BrowserManager(
        allow_local=False,
        resolver=lambda host, _port: ["93.184.216.34"] if host == "public.example.test" else [],
    )
    guard = browser_run._ContextGuardState()
    handler = manager._build_route_handler(guard)
    await handler(_FakeRoute())  # type: ignore[arg-type]

    assert calls["aborted"] is False
    assert calls["fetched"] is True
    assert guard.blocked_count == 0
    assert guard.final_navigation_url == "https://public.example.test/page"


async def test_navigation_unreachable_timeout_closed_and_polling_settle(
    local_server: tuple[int, dict[str, int]],
) -> None:
    port, _hits = local_server
    closed_port = _find_closed_port()
    manager = BrowserManager(allow_local=True)
    await manager.start()
    try:
        async with manager.safe_context() as (ctx, guard):
            page = await ctx.new_page()

            # Unreachable target
            with pytest.raises(BrowserNavigationError) as unreach:
                await manager.navigate_to(
                    page, f"http://127.0.0.1:{closed_port}/", guard=guard, timeout_ms=4000
                )
            assert unreach.value.code == "unreachable"

            # Navigation timeout
            with pytest.raises(BrowserTimeoutError):
                await manager.navigate_to(
                    page, f"http://127.0.0.1:{port}/slow", guard=guard, timeout_ms=300
                )

            # Bounded settle on continuously polling page (never hangs on networkidle)
            start = time.monotonic()
            poll_res = await manager.navigate_to(
                page,
                f"http://127.0.0.1:{port}/polling",
                guard=guard,
                settle=True,
                settle_max_ms=600,
            )
            elapsed = time.monotonic() - start
            assert poll_res.status == 200
            assert elapsed < 3.0

            # Closed page raises BrowserClosedError
            await page.close()
            with pytest.raises(BrowserClosedError):
                await manager.navigate_to(page, f"http://127.0.0.1:{port}/ok", guard=guard)
    finally:
        await manager.stop()
