"""Phase 12 end-to-end Playwright verification across /, /sample, /audit, themes & viewports."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from playwright.async_api import async_playwright

VIEWPORTS = [
    (1440, 900),
    (1360, 768),
    (1024, 768),
    (768, 1024),
    (390, 844),
]

DEMO_DIR = ROOT / "demo"


def _start_demo_server() -> tuple[ThreadingHTTPServer, threading.Thread, str]:
    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(DEMO_DIR), **kwargs)

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{port}"


def _wait_http(url: str, timeout_s: float = 30.0) -> None:
    import urllib.request

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for {url}")


async def _check_page_quality(page, label: str) -> None:
    overflow = await page.evaluate(
        "() => document.documentElement.scrollWidth > window.innerWidth + 1"
    )
    assert not overflow, f"Horizontal overflow detected on {label}"
    broken_imgs = await page.evaluate(
        """() => Array.from(document.querySelectorAll('img'))
          .filter(img => {
            const st = window.getComputedStyle(img);
            return st.display !== 'none' && (!img.complete || img.naturalWidth === 0);
          })
          .map(img => img.getAttribute('src'))"""
    )
    assert broken_imgs == [], f"Broken images on {label}: {broken_imgs}"


async def run_e2e(frontend_url: str, backend_url: str, demo_url: str) -> None:
    console_errors: list[str] = []
    sample_api_calls: list[str] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            # 1. Landing page + Sample page (verify ZERO backend calls on /sample) across viewports & themes
            for theme in ("dark", "light"):
                for w, h in VIEWPORTS:
                    ctx = await browser.new_context(viewport={"width": w, "height": h})
                    page = await ctx.new_page()
                    page.on(
                        "console",
                        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
                    )
                    page.on(
                        "request",
                        lambda req: sample_api_calls.append(req.url)
                        if "/sample" in page.url and backend_url in req.url
                        else None,
                    )

                    await page.goto(f"{frontend_url}/", wait_until="load")
                    await page.evaluate(
                        "(t) => { localStorage.setItem('uiautopsy_theme_v1', t); document.documentElement.setAttribute('data-theme', t); }",
                        theme,
                    )
                    await page.wait_for_timeout(120)
                    await _check_page_quality(page, f"/ {theme} {w}x{h}")

                    await page.goto(f"{frontend_url}/sample", wait_until="load")
                    await page.evaluate(
                        "(t) => { document.documentElement.setAttribute('data-theme', t); }",
                        theme,
                    )
                    await page.wait_for_timeout(120)
                    await _check_page_quality(page, f"/sample {theme} {w}x{h}")

                    # Lightbox + Escape + Filter check once
                    if theme == "dark" and (w, h) == (1440, 900):
                        await page.get_by_role("button", name="Enlarge captured page snapshot").click()
                        await page.get_by_role("dialog").wait_for(state="visible")
                        await page.keyboard.press("Escape")
                        await page.get_by_role("dialog").wait_for(state="hidden")
                        await page.get_by_role("button", name="Broken (4)").click()
                        assert await page.locator("article").count() == 4
                        await page.get_by_role("button", name="All (6)").click()
                        assert await page.locator("article").count() == 6

                    await page.goto(f"{frontend_url}/audit", wait_until="load")
                    await page.evaluate(
                        "(t) => { document.documentElement.setAttribute('data-theme', t); }",
                        theme,
                    )
                    await page.wait_for_timeout(180)
                    await _check_page_quality(page, f"/audit {theme} {w}x{h}")
                    if (theme == "dark" and (w, h) == (1440, 900)) or (theme == "light" and (w, h) == (390, 844)):
                        await page.screenshot(path=f"/Users/vishal/.gemini/antigravity/brain/f2f08261-0842-492c-81c8-2de11486e9ce/scratch/audit-{theme}-{w}x{h}.png")
                    await ctx.close()

            assert sample_api_calls == [], f"/sample made unexpected backend calls: {sample_api_calls}"

            # 2. Full /audit interactive workflow (broken demo scan -> audit -> DetailPanel -> mocked chat/fix -> export -> cancel/auth error)
            ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
            page = await ctx.new_page()
            sample_png = str(ROOT / "frontend" / "public" / "sample" / "snapshot.png")

            # Intercept /fixes and /chat with deterministic mocked Gemma 4 responses
            async def mock_assist(route):
                url = route.request.url
                if url.endswith("/fixes"):
                    await route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps(
                            {
                                "likely_cause": "Mocked handler unbound cause.",
                                "suggested_change": "Bind click event handler.",
                                "copy_prompt": "Fix the dead button handler.",
                                "grouped_issues": [{"group_title": "Dead", "control_ids": [1], "summary": "No-op"}],
                                "cause_is_guess": True,
                                "model": "gemma-4-26b-a4b-it",
                            }
                        ),
                    )
                elif url.endswith("/chat"):
                    await route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps(
                            {
                                "reply": "Mocked Gemma 4 reply explaining the control.",
                                "model": "gemma-4-26b-a4b-it",
                                "used_context": True,
                            }
                        ),
                    )
                else:
                    await route.continue_()

            await page.route(f"{backend_url}/fixes", mock_assist)
            await page.route(f"{backend_url}/chat", mock_assist)

            await page.goto(f"{frontend_url}/audit", wait_until="load")
            await page.get_by_placeholder("https://example.com").first.fill(f"{demo_url}/broken/index.html")
            await page.get_by_label("I have permission to audit this website").first.check()
            await page.locator('input[type="file"][accept="image/png,image/jpeg"]').first.set_input_files(sample_png)

            # Set credentials via AccessModal
            await page.get_by_role("button", name="Set Access Code / Gemma Key").first.click()
            await page.get_by_placeholder("Enter access code").fill("e2e-test-code")
            await page.get_by_role("button", name="Save credentials (RAM only)").click()

            # Start scan and wait for discovered controls
            await page.get_by_role("button", name="Start scan ↗").first.click()
            await page.get_by_text("Page Snapshot").first.wait_for(state="visible", timeout=30_000)
            await page.wait_for_timeout(400)

            # Audit 2 controls (fast deterministic check: Toggle dark mode + About)
            await page.get_by_role("button", name="None").click()
            await page.wait_for_timeout(150)
            await page.get_by_label("Select control #1 for audit").first.click()
            await page.wait_for_timeout(150)
            await page.get_by_label("Select control #2 for audit").first.click()
            await page.wait_for_timeout(200)
            start_audit_btns = await page.get_by_role("button", name="Start audit").all_inner_texts()
            print("START_AUDIT_BTNS:", start_audit_btns)
            await page.get_by_role("button", name="Start audit (2)").first.click()
            await page.get_by_text("DONE · New").wait_for(state="visible", timeout=45_000)

            # Open DetailPanel, verify tabs + mocked Fix generation
            await page.get_by_role("button", name="Inspect control #1 Toggle dark mode").first.click()
            await page.get_by_role("dialog", name="Control inspector").wait_for(state="visible")
            await page.get_by_role("tab", name="evidence").click()
            await page.get_by_role("tab", name="fix").click()
            await page.get_by_role("button", name="Generate fix suggestion").click()
            await page.get_by_text("Mocked handler unbound cause.").wait_for(state="visible", timeout=10_000)
            await page.keyboard.press("Escape")
            await page.get_by_role("dialog", name="Control inspector").wait_for(state="hidden")

            # Test Export menu opens
            await page.get_by_role("button", name="Export ▾").click()
            await page.get_by_role("menuitem", name="Download HTML report (text-only)").wait_for(state="visible")
            await page.keyboard.press("Escape")

            # Test mocked Chat dock
            await page.get_by_placeholder("Ask Gemma 4 about this audit...").fill("Why is Toggle dark mode broken?")
            await page.get_by_role("button", name="Send").click()
            await page.get_by_text("Mocked Gemma 4 reply explaining the control.").wait_for(state="visible", timeout=10_000)

            await ctx.close()

        finally:
            await browser.close()

    assert console_errors == [], f"Browser console errors detected: {console_errors}"
    print("E2E_ALL_PASSED=true")


def main() -> None:
    demo_srv, demo_thread, demo_url = _start_demo_server()
    be_env = {
        **os.environ,
        "ALLOW_LOCAL": "true",
        "ACCESS_CODE": "e2e-test-code",
        "FRONTEND_ORIGIN": "http://127.0.0.1:3100,http://localhost:3100",
        "PYTHONPATH": str(ROOT / "backend"),
    }
    fe_env = {
        **os.environ,
        "NEXT_PUBLIC_API_URL": "http://localhost:8000",
    }
    be_proc = subprocess.Popen(
        [str(ROOT / "backend" / ".venv" / "bin" / "uvicorn"), "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--workers", "1"],
        cwd=str(ROOT / "backend"),
        env=be_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fe_proc = subprocess.Popen(
        ["npx", "next", "start", "-p", "3100", "-H", "127.0.0.1"],
        cwd=str(ROOT / "frontend"),
        env=fe_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_http("http://localhost:8000/health")
        _wait_http("http://127.0.0.1:3100/")
        asyncio.run(run_e2e("http://127.0.0.1:3100", "http://localhost:8000", demo_url))
    finally:
        be_proc.terminate()
        fe_proc.terminate()
        try:
            be_proc.wait(timeout=5)
        except Exception:
            be_proc.kill()
        try:
            fe_proc.wait(timeout=5)
        except Exception:
            fe_proc.kill()
        demo_srv.shutdown()
        demo_srv.server_close()
        demo_thread.join(timeout=2)


if __name__ == "__main__":
    main()
