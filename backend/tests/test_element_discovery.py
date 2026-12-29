"""Phase 5 real-Chromium tests for DOM discovery, visibility, sections, slices, pagination, and demos."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.browser import (
    COLLECT_CONTROLS_JS,
    SUPPORTED_ARIA_ROLES,
    BrowserManager,
    BrowserNavigationError,
    compute_slice_offsets,
    parse_collected_controls,
)

DEMO_DIR = Path(__file__).resolve().parents[2] / "demo"


@pytest.fixture(scope="module")
def discovery_server() -> Iterator[int]:
    """Controlled local fixture server exercising all Phase 5 discovery cases."""
    rich_html = b"""<!doctype html>
<html>
<head>
  <title>Discovery Fixture</title>
  <style>
    body { margin: 0; font-family: monospace; }
    .box { margin: 8px; padding: 8px 12px; display: inline-block; }
    .hidden-display { display: none; }
    .hidden-vis { visibility: hidden; }
    .zero-size { width: 0; height: 0; padding: 0; border: 0; overflow: hidden; }
    .tiny { width: 2px; height: 2px; padding: 0; border: 0; overflow: hidden; }
  </style>
</head>
<body>
  <header>
    <button id="btn-primary" class="box">Primary Action</button>
    <button id="btn-aria" class="box" role="button" aria-label="Icon Close"><span>X</span></button>
    <button id="btn-disabled" class="box" disabled>Disabled Action</button>
    <a id="lnk-docs" class="box" href="/docs">Read Docs</a>
    <a id="lnk-img" class="box" href="/home"><img src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==" alt="Brand Home" width="24" height="24" /></a>
    <a id="lnk-nohref" class="box">Anchor Without Href</a>
  </header>

  <section>
    <label for="inp-email">Email Address</label>
    <input id="inp-email" type="email" placeholder="user@example.com" class="box" />
    <span id="lbl-search">Global Search</span>
    <input id="inp-search" type="search" aria-labelledby="lbl-search" class="box" />
    <input id="inp-hidden" type="hidden" value="secret" />
    <input id="inp-placeholder" type="text" placeholder="Fallback Placeholder" class="box" />
    <input id="inp-submit" type="submit" value="Send Form" class="box" />
    <textarea id="ta-notes" placeholder="Additional Notes" class="box"></textarea>
    <label for="sel-plan">Plan Tier</label>
    <select id="sel-plan" class="box"><option>Free</option><option>Pro</option></select>
  </section>

  <section>
    <div id="aria-link" class="box" role="link" tabindex="0">Aria Link</div>
    <div id="aria-checkbox" class="box" role="checkbox" aria-checked="false">Aria Checkbox</div>
    <div id="aria-radio" class="box" role="radio" aria-checked="true">Aria Radio</div>
    <div id="aria-switch" class="box" role="switch" aria-checked="false">Aria Switch</div>
    <div id="aria-tab" class="box" role="tab">Aria Tab</div>
    <div id="aria-menuitem" class="box" role="menuitem">Aria Menu Item</div>
    <div id="aria-combobox" class="box" role="combobox">Aria Combobox</div>
    <div id="aria-option" class="box" role="option">Aria Option</div>
    <div id="aria-btn-disabled" class="box" role="button" aria-disabled="true">Aria Disabled</div>
  </section>

  <section>
    <button id="btn-hidden-display" class="hidden-display">Hidden Display</button>
    <div class="hidden-display"><button id="btn-hidden-ancestor">Hidden Ancestor</button></div>
    <button id="btn-hidden-vis" class="hidden-vis">Hidden Visibility</button>
    <button id="btn-hidden-attr" hidden>Hidden Attr</button>
    <button id="btn-aria-hidden" aria-hidden="true">Aria Hidden</button>
    <button id="btn-zero" class="zero-size">Zero</button>
    <button id="btn-tiny" class="tiny">Tiny</button>
  </section>
</body>
</html>"""

    delayed_html = b"""<!doctype html>
<html>
<head><title>Delayed Fixture</title></head>
<body>
  <button id="btn-initial">Initial Button</button>
  <script>
    setTimeout(() => {
      const b = document.createElement("button");
      b.id = "btn-delayed";
      b.textContent = "Delayed Button";
      document.body.appendChild(b);
    }, 350);
  </script>
</body>
</html>"""

    active_polling_html = b"""<!doctype html>
<html>
<head><title>Active Mutating Page</title></head>
<body>
  <button id="btn-static">Static Button</button>
  <div id="wrap"></div>
  <script>
    let n = 0;
    setInterval(() => {
      fetch('/tick').catch(() => {});
      n += 1;
      if (n <= 20) {
        const b = document.createElement("button");
        b.textContent = "Dynamic " + n;
        document.getElementById("wrap").appendChild(b);
      }
    }, 150);
  </script>
</body>
</html>"""

    tall_sections_html = b"""<!doctype html>
<html>
<head><title>Tall Sections</title></head>
<body style="margin:0;height:3000px;position:relative;">
  <button id="top-btn" style="position:absolute;top:120px;left:20px;width:160px;height:40px;">Top Control</button>
  <button id="mid-btn" style="position:absolute;top:1480px;left:20px;width:160px;height:40px;">Middle Control</button>
  <button id="bot-btn" style="position:absolute;top:2800px;left:20px;width:160px;height:40px;">Bottom Control</button>
</body>
</html>"""

    very_tall_html = b"""<!doctype html>
<html>
<head><title>Very Tall</title></head>
<body style="margin:0;height:20000px;position:relative;">
  <button style="position:absolute;top:100px;left:20px;">Start</button>
  <button style="position:absolute;top:19800px;left:20px;">End</button>
</body>
</html>"""

    many_buttons_html = (
        b"<!doctype html><html><head><title>Many Controls</title></head><body>"
        + b"".join(
            f'<button id="b-{i}" style="margin:4px;padding:6px 10px;">Control {i:02d}</button>'.encode()
            for i in range(1, 36)
        )
        + b"</body></html>"
    )

    empty_html = b"<!doctype html><html><head><title>Empty</title></head><body><p>Nothing interactive here.</p></body></html>"

    pages = {
        "/rich": rich_html,
        "/delayed": delayed_html,
        "/active": active_polling_html,
        "/tall": tall_sections_html,
        "/very-tall": very_tall_html,
        "/many": many_buttons_html,
        "/empty": empty_html,
    }

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, content_type: str = "text/html") -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/tick":
                self._send(200, b"ok", "text/plain")
                return
            body = pages.get(self.path)
            if body is None:
                self._send(404, b"not found", "text/plain")
                return
            self._send(200, body)

        def log_message(self, _format: str, *_args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="module")
def demo_server() -> Iterator[int]:
    """Static HTTP server serving the standalone TaskBoard demo/ directory."""

    class QuietDemoHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, directory=str(DEMO_DIR), **kwargs)  # type: ignore[arg-type]

        def log_message(self, _format: str, *_args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), QuietDemoHandler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        server.shutdown()
        server.server_close()


def test_compute_slice_offsets_and_pagination_unit() -> None:
    assert compute_slice_offsets(720, 720) == [("Top", 0)]
    assert compute_slice_offsets(1400, 720) == [("Top", 0), ("Bottom", 680)]
    assert compute_slice_offsets(3000, 720) == [("Top", 0), ("Middle", 1140), ("Bottom", 2280)]
    assert len(compute_slice_offsets(50000, 720)) == 3

    # Empty page pagination
    empty = parse_collected_controls([], batch_offset=10)
    assert empty.controls == []
    assert empty.total_available_controls == 0
    assert empty.batch_offset == 0
    assert empty.offset_reset is False
    assert empty.has_more_controls is False

    # Out-of-range offset wraps cleanly to 0 with warning
    sample = [
        {"tag": "button", "role": "button", "name": f"B{i}", "box": {"x": 10, "y": i * 20, "w": 80, "h": 16}, "locator": f"#b{i}"}
        for i in range(1, 6)
    ]
    wrapped = parse_collected_controls(sample, batch_offset=16, max_controls=30)
    assert wrapped.offset_reset is True
    assert wrapped.batch_offset == 0
    assert wrapped.total_available_controls == 5
    assert len(wrapped.controls) == 5
    assert wrapped.warning is not None and "reset to offset 0" in wrapped.warning


async def test_element_types_aria_roles_names_dedup_and_visibility(
    discovery_server: int,
) -> None:
    manager = BrowserManager(allow_local=True)
    await manager.start()
    try:
        result = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/rich",
            capture_slices=False,
        )
        names = [c.name for c in result.controls]
        roles = {c.role for c in result.controls}
        locators = [c.locator for c in result.controls]
        by_locator = {c.locator: c for c in result.controls}

        # No duplicate elements matched across button + role="button".
        assert len(locators) == len(set(locators))
        assert by_locator["#btn-aria"].name == "Icon Close"
        assert by_locator["#btn-disabled"].disabled is True
        assert by_locator["#aria-btn-disabled"].disabled is True
        assert by_locator["#btn-primary"].disabled is False

        # Links, inputs, textarea, select, and accessible name precedence.
        assert by_locator["#lnk-docs"].href == "/docs"
        assert by_locator["#lnk-img"].name == "Brand Home"
        assert "#lnk-nohref" not in by_locator
        assert by_locator["#inp-email"].name == "Email Address"
        assert by_locator["#inp-email"].input_type == "email"
        assert by_locator["#inp-search"].name == "Global Search"
        assert "#inp-hidden" not in by_locator
        assert by_locator["#inp-placeholder"].name == "Fallback Placeholder"
        assert by_locator["#inp-submit"].name == "Send Form"
        assert by_locator["#ta-notes"].tag == "textarea"
        assert by_locator["#ta-notes"].name == "Additional Notes"
        assert by_locator["#sel-plan"].tag == "select"
        assert by_locator["#sel-plan"].name == "Plan Tier"

        # All supported ARIA roles discovered.
        for aria_role in SUPPORTED_ARIA_ROLES:
            assert aria_role in roles, f"Missing ARIA role: {aria_role}"

        # Hidden, ancestor-hidden, visibility-hidden, zero/tiny elements excluded.
        for excluded_name in (
            "Hidden Display",
            "Hidden Ancestor",
            "Hidden Visibility",
            "Hidden Attr",
            "Aria Hidden",
            "Zero",
            "Tiny",
        ):
            assert excluded_name not in names

        # Context cleaned up cleanly.
        assert manager.active_context_count == 0
    finally:
        await manager.stop()


async def test_delayed_controls_and_bounded_active_page(
    discovery_server: int,
) -> None:
    manager = BrowserManager(allow_local=True)
    await manager.start()
    try:
        delayed = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/delayed",
            capture_slices=False,
            settle_max_ms=2500,
        )
        delayed_names = {c.name for c in delayed.controls}
        assert "Initial Button" in delayed_names
        assert "Delayed Button" in delayed_names

        start = time.monotonic()
        active = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/active",
            capture_slices=False,
            settle_max_ms=1000,
        )
        elapsed = time.monotonic() - start
        assert elapsed < 3.5
        assert len(active.controls) >= 1
        assert manager.active_context_count == 0
    finally:
        await manager.stop()


async def test_vertical_sections_slices_and_scroll_restoration(
    discovery_server: int,
) -> None:
    manager = BrowserManager(allow_local=True)
    await manager.start()
    try:
        full_res = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/tall", section="full"
        )
        top_res = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/tall", section="top", capture_slices=False
        )
        mid_res = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/tall", section="middle", capture_slices=False
        )
        bot_res = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/tall", section="bottom", capture_slices=False
        )

        assert [c.name for c in full_res.controls] == [
            "Top Control",
            "Middle Control",
            "Bottom Control",
        ]
        assert [c.name for c in top_res.controls] == ["Top Control"]
        assert [c.name for c in mid_res.controls] == ["Middle Control"]
        assert [c.name for c in bot_res.controls] == ["Bottom Control"]

        # Exact 3 slices with correct Top / Middle / Bottom offsets.
        assert [s.label for s in full_res.slices] == ["Top", "Middle", "Bottom"]
        assert full_res.slices[0].y_offset == 0
        assert full_res.slices[1].y_offset == (full_res.page_height - full_res.viewport_height) // 2
        assert full_res.slices[2].y_offset == full_res.page_height - full_res.viewport_height
        assert all(len(s.image_bytes) > 0 for s in full_res.slices)

        # Very tall page still caps at exactly 3 viewport slices.
        very_tall = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/very-tall", section="full"
        )
        assert len(very_tall.slices) == 3
        assert very_tall.page_height >= 20000

        # Original scroll position restored even when slice screenshot raises.
        async with manager.safe_context() as (ctx, guard):
            page = await ctx.new_page()
            await manager.navigate_to(
                page, f"http://127.0.0.1:{discovery_server}/tall", guard=guard, settle=False
            )
            await page.evaluate("() => window.scrollTo({ top: 450, behavior: 'instant' })")
            await manager.collect_controls_from_page(page, capture_slices=True, settle_max_ms=300)
            restored_y = await page.evaluate("() => Math.round(window.scrollY)")
            assert restored_y == 450

            # Failure during screenshot still restores scroll.
            await page.evaluate("() => window.scrollTo({ top: 600, behavior: 'instant' })")
            orig_screenshot = page.screenshot

            async def _fail_shot(**_kwargs: object) -> bytes:
                raise RuntimeError("simulated screenshot failure")

            page.screenshot = _fail_shot  # type: ignore[method-assign]
            with pytest.raises(RuntimeError, match="simulated screenshot failure"):
                await manager.collect_controls_from_page(page, capture_slices=True, settle_max_ms=300)
            page.screenshot = orig_screenshot  # type: ignore[method-assign]
            restored_after_err = await page.evaluate("() => Math.round(window.scrollY)")
            assert restored_after_err == 600
        assert manager.active_context_count == 0
    finally:
        await manager.stop()


async def test_batch_pagination_and_empty_page(discovery_server: int) -> None:
    manager = BrowserManager(allow_local=True)
    await manager.start()
    try:
        batch1 = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/many",
            batch_offset=0,
            capture_slices=False,
        )
        assert batch1.total_available_controls == 35
        assert len(batch1.controls) == 30
        assert batch1.has_more_controls is True
        assert batch1.omitted_controls == 5
        assert batch1.offset_reset is False
        assert batch1.controls[0].name == "Control 01"
        assert batch1.controls[-1].name == "Control 30"

        batch2 = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/many",
            batch_offset=30,
            capture_slices=False,
        )
        assert batch2.total_available_controls == 35
        assert len(batch2.controls) == 5
        assert batch2.has_more_controls is False
        assert batch2.batch_offset == 30
        assert batch2.controls[0].name == "Control 31"
        assert batch2.controls[-1].name == "Control 35"

        wrapped = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/many",
            batch_offset=50,
            capture_slices=False,
        )
        assert wrapped.offset_reset is True
        assert wrapped.batch_offset == 0
        assert len(wrapped.controls) == 30
        assert wrapped.warning is not None

        empty = await manager.scan_page(
            f"http://127.0.0.1:{discovery_server}/empty",
            batch_offset=5,
            capture_slices=False,
        )
        assert empty.total_available_controls == 0
        assert empty.controls == []
        assert empty.batch_offset == 0
        assert empty.offset_reset is False
    finally:
        await manager.stop()


async def test_scan_page_preserves_ssrf_guard_and_cleanup(discovery_server: int) -> None:
    strict_manager = BrowserManager(allow_local=False)
    await strict_manager.start()
    try:
        with pytest.raises(BrowserNavigationError) as exc_info:
            await strict_manager.scan_page(f"http://127.0.0.1:{discovery_server}/rich")
        assert exc_info.value.code == "bad_url"
        assert strict_manager.active_context_count == 0
    finally:
        await strict_manager.stop()

    # Invalid section raises without leaking contexts.
    with pytest.raises(ValueError, match="Unsupported section"):
        await strict_manager.scan_page("https://example.com", section="invalid")  # type: ignore[arg-type]

    assert "querySelectorAll" in COLLECT_CONTROLS_JS


async def test_discovery_on_taskboard_broken_and_fixed_demos(demo_server: int) -> None:
    manager = BrowserManager(allow_local=True)
    await manager.start()
    try:
        broken = await manager.scan_page(
            f"http://127.0.0.1:{demo_server}/broken/index.html",
            capture_slices=True,
        )
        fixed = await manager.scan_page(
            f"http://127.0.0.1:{demo_server}/fixed/index.html",
            capture_slices=True,
        )

        broken_sig = [(c.tag, c.role, c.name, c.disabled) for c in broken.controls]
        fixed_sig = [(c.tag, c.role, c.name, c.disabled) for c in fixed.controls]

        assert broken.total_available_controls == 17
        assert fixed.total_available_controls == 17
        assert broken_sig == fixed_sig

        names = {c.name for c in broken.controls}
        for expected in (
            "Toggle dark mode",
            "About",
            "New task title",
            "Add task",
            "Search tasks",
            "Search",
            "Clear completed",
            "Delete Review design mockup",
            "Mark Review design mockup complete",
        ):
            assert expected in names

        # Hidden Close button inside closed About modal must be excluded.
        assert "Close" not in names
        assert len(broken.slices) >= 1
        assert manager.active_context_count == 0
    finally:
        await manager.stop()
