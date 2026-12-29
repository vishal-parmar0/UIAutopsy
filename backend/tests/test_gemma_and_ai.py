"""Phase 7 mocked tests for Gemma 4 client, strict parsing, failover, separation, and API integration."""

from __future__ import annotations

import asyncio
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import ALLOWED_GEMMA_MODELS, Settings
from app.deps import AuthContext
from app.gemma import (
    DesignMismatchError,
    GemmaClient,
    GemmaInvalidKeyError,
    GemmaParseError,
    GemmaQuotaError,
    GemmaTimeoutError,
    GemmaUnavailableError,
    default_gemma_factory,
    parse_ai_assessment_reply,
    parse_understand_reply,
    resize_image_for_model,
)
from app.main import create_app
from app.models import AuditResult, Box, Control, DeterministicVerdict, Plan


class _FakeHttpError(RuntimeError):
    def __init__(self, status_code: int, message: str = "error") -> None:
        super().__init__(message)
        self.status_code = status_code


def _make_png_bytes(width: int = 1280, height: int = 720, color: tuple[int, int, int] = (20, 40, 80)) -> bytes:
    img = Image.new("RGB", (width, height), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _sample_control_and_result(status: str = "broken") -> tuple[Control, Plan, AuditResult]:
    ctrl = Control(
        id=1,
        role="button",
        name="Toggle dark mode",
        box=Box(x=10, y=20, w=120, h=36),
        locator="#theme-toggle",
        tag="button",
    )
    plan = Plan(
        control_id=1,
        purpose="Switch light/dark theme",
        expected_change="Root data-theme attribute toggles and background color changes.",
    )
    det = DeterministicVerdict(
        status=status,  # type: ignore[arg-type]
        reason="No change observed across 2 isolated attempts.",
        evidence=["attempts=2", "diffs=[]"],
        confidence="medium",
        limitations=["Non-DOM effects cannot be automatically confirmed."],
    )
    res = AuditResult(
        control_id=1,
        status=status,  # type: ignore[arg-type]
        decided_by="code",
        reason=det.reason,
        deterministic_verdict=det,
        interaction_type="click",
        initial_url="http://127.0.0.1/broken",
        final_url="http://127.0.0.1/broken",
        duration_ms=420,
        tries=2,
        diffs=[],
    )
    return ctrl, plan, res


def test_gemma_model_allowlist_and_repr_hides_key() -> None:
    for model in ALLOWED_GEMMA_MODELS:
        client = GemmaClient(api_key="test-key-1234567890", model=model)
        assert model in repr(client)
        assert "test-key-1234567890" not in repr(client)

    for bad_model in ("gemini-2.5-flash", "gemini-2.0-pro", "gpt-4o", "claude-3", ""):
        with pytest.raises(ValueError, match="Gemma 4"):
            GemmaClient(api_key="test-key-1234567890", model=bad_model)

    with pytest.raises(ValueError, match="key"):
        GemmaClient(api_key="short", model=ALLOWED_GEMMA_MODELS[0])


def test_resize_image_for_model_outputs_compressed_jpeg() -> None:
    large = _make_png_bytes(1400, 900)
    compressed = resize_image_for_model(large)
    with Image.open(io.BytesIO(compressed)) as img:
        assert img.format == "JPEG"
        assert img.width == 768
        assert img.height == 494


def test_byok_never_falls_back_to_server_key() -> None:
    settings = Settings(gemini_api_key="server-secret-key-99999", access_code="code-123")
    byok_auth = AuthContext(mode="user_key", owner_hash="a" * 64, gemma_key="visitor-key-12345")
    client = default_gemma_factory(byok_auth, settings)
    assert client is not None
    assert client._api_key == "visitor-key-12345"

    empty_byok = AuthContext(mode="user_key", owner_hash="b" * 64, gemma_key=None)
    assert default_gemma_factory(empty_byok, settings) is None

    code_auth = AuthContext(mode="code", owner_hash="c" * 64, gemma_key=None)
    server_client = default_gemma_factory(code_auth, settings)
    assert server_client is not None
    assert server_client._api_key == "server-secret-key-99999"


@pytest.mark.asyncio
async def test_analyze_control_evidence_valid_with_vision_and_missing_screenshots() -> None:
    seen_calls: list[tuple[str, list[Any]]] = []

    async def fake_gen(model: str, contents: list[Any], max_tokens: int) -> str:
        seen_calls.append((model, contents))
        return json.dumps(
            {
                "explanation": "The dark mode toggle produced zero DOM or theme changes across two isolated clicks.",
                "what_happened": "Button was clicked twice in fresh browser contexts.",
                "why_verdict": "No style, attribute, or storage diffs were observed.",
                "potential_issue": "Click handler appears unbound or empty.",
                "suggested_fix": "Toggle document.documentElement.dataset.theme in the click handler.",
                "technical_guidance": "Verify event listener registration and CSS theme selectors.",
                "uncertainty": "",
                "agrees_with_deterministic": True,
                "suggested_status": "broken",
                "disagreement_reason": "",
            }
        )

    client = GemmaClient(api_key="test-key-1234567890", generate_fn=fake_gen, retry_delay_s=0)
    ctrl, plan, res = _sample_control_and_result("broken")
    png = _make_png_bytes(1000, 500)

    # With screenshots -> includes image Parts
    with_imgs = await client.analyze_control_evidence(
        control=ctrl, plan=plan, result=res, before_png=png, after_png=png
    )
    assert with_imgs.status == "completed"
    assert with_imgs.model == "gemma-4-26b-a4b-it"
    assert with_imgs.agrees_with_deterministic is True
    assert len(seen_calls[0][1]) == 5  # prompt + 2 labels + 2 Part objects

    # Without screenshots -> text-only fallback, records missing screenshot limitation
    text_only = await client.analyze_control_evidence(
        control=ctrl, plan=plan, result=res, before_png=None, after_png=None
    )
    assert text_only.status == "completed"
    assert len(seen_calls[1][1]) == 1
    assert "screenshot" in text_only.uncertainty.lower()


@pytest.mark.asyncio
async def test_repair_retry_and_invalid_json_failure() -> None:
    calls = 0

    async def repairable_gen(model: str, contents: list[Any], max_tokens: int) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "not json at all"
        return json.dumps(
            {
                "explanation": "Repaired valid JSON explanation.",
                "agrees_with_deterministic": True,
                "suggested_status": "broken",
            }
        )

    ctrl, plan, res = _sample_control_and_result("broken")
    client = GemmaClient(api_key="test-key-1234567890", generate_fn=repairable_gen, retry_delay_s=0)
    repaired = await client.analyze_control_evidence(
        control=ctrl, plan=plan, result=res, before_png=None, after_png=None
    )
    assert calls == 2
    assert repaired.status == "completed"
    assert repaired.explanation == "Repaired valid JSON explanation."

    async def always_bad(model: str, contents: list[Any], max_tokens: int) -> str:
        return "{broken json"

    bad_client = GemmaClient(api_key="test-key-1234567890", generate_fn=always_bad, retry_delay_s=0)
    with pytest.raises(GemmaParseError):
        await bad_client.analyze_control_evidence(
            control=ctrl, plan=plan, result=res, before_png=None, after_png=None
        )


@pytest.mark.asyncio
async def test_failover_503_only_and_no_failover_on_401_429_timeout() -> None:
    # 503 on 26b -> fails over strictly to sibling Gemma 4 31b
    tried_503: list[str] = []

    async def overload_26b(model: str, contents: list[Any], max_tokens: int) -> str:
        tried_503.append(model)
        if model == "gemma-4-26b-a4b-it":
            raise _FakeHttpError(503, "503 UNAVAILABLE")
        return json.dumps({"explanation": "Answered by sibling 31b.", "suggested_status": "broken"})

    ctrl, plan, res = _sample_control_and_result("broken")
    client_503 = GemmaClient(
        api_key="test-key-1234567890",
        model="gemma-4-26b-a4b-it",
        max_retries=1,
        retry_delay_s=0,
        generate_fn=overload_26b,
    )
    out = await client_503.analyze_control_evidence(
        control=ctrl, plan=plan, result=res, before_png=None, after_png=None
    )
    assert out.model == "gemma-4-31b-it"
    assert tried_503 == ["gemma-4-26b-a4b-it", "gemma-4-26b-a4b-it", "gemma-4-31b-it"]

    # Both 503 -> GemmaUnavailableError
    async def both_down(model: str, contents: list[Any], max_tokens: int) -> str:
        raise _FakeHttpError(504, "504 DEADLINE_EXCEEDED")

    down_client = GemmaClient(api_key="test-key-1234567890", max_retries=0, retry_delay_s=0, generate_fn=both_down)
    with pytest.raises(GemmaUnavailableError):
        await down_client.analyze_control_evidence(
            control=ctrl, plan=plan, result=res, before_png=None, after_png=None
        )

    # 401 invalid key -> immediate abort, ZERO failover
    tried_401: list[str] = []

    async def bad_key(model: str, contents: list[Any], max_tokens: int) -> str:
        tried_401.append(model)
        raise _FakeHttpError(401, "401 Unauthorized")

    key_client = GemmaClient(api_key="test-key-1234567890", max_retries=1, retry_delay_s=0, generate_fn=bad_key)
    with pytest.raises(GemmaInvalidKeyError):
        await key_client.analyze_control_evidence(
            control=ctrl, plan=plan, result=res, before_png=None, after_png=None
        )
    assert tried_401 == ["gemma-4-26b-a4b-it"]

    # 429 quota -> immediate abort, ZERO failover
    tried_429: list[str] = []

    async def quota_err(model: str, contents: list[Any], max_tokens: int) -> str:
        tried_429.append(model)
        raise _FakeHttpError(429, "429 RESOURCE_EXHAUSTED")

    quota_client = GemmaClient(api_key="test-key-1234567890", max_retries=1, retry_delay_s=0, generate_fn=quota_err)
    with pytest.raises(GemmaQuotaError):
        await quota_client.analyze_control_evidence(
            control=ctrl, plan=plan, result=res, before_png=None, after_png=None
        )
    assert tried_429 == ["gemma-4-26b-a4b-it"]

    # Timeout -> GemmaTimeoutError after retry
    async def timeout_err(model: str, contents: list[Any], max_tokens: int) -> str:
        raise TimeoutError("timed out")

    t_client = GemmaClient(api_key="test-key-1234567890", max_retries=1, retry_delay_s=0, generate_fn=timeout_err)
    with pytest.raises(GemmaTimeoutError):
        await t_client.analyze_control_evidence(
            control=ctrl, plan=plan, result=res, before_png=None, after_png=None
        )


def test_parse_disagreement_and_design_mismatch_gate() -> None:
    assessment = parse_ai_assessment_reply(
        json.dumps(
            {
                "explanation": "This may trigger a backend-only action.",
                "agrees_with_deterministic": True,  # conflicting with suggested_status below
                "suggested_status": "unclear",
            }
        ),
        deterministic_status="broken",
        model="gemma-4-26b-a4b-it",
    )
    assert assessment.agrees_with_deterministic is False
    assert assessment.suggested_status == "unclear"
    assert assessment.disagreement_reason is not None

    with pytest.raises(DesignMismatchError):
        parse_understand_reply(
            json.dumps(
                {
                    "design_matches_page": False,
                    "match_confidence": "high",
                    "mismatch_reason": "Design shows a login page instead of TaskBoard.",
                }
            ),
            valid_control_ids={1, 2},
        )

    # Low confidence mismatch does NOT abort scan
    ok = parse_understand_reply(
        json.dumps(
            {
                "design_matches_page": False,
                "match_confidence": "low",
                "mismatch_reason": "Slightly cropped screenshot.",
                "plans": [
                    {
                        "control_id": 1,
                        "purpose": "Click me",
                        "expected_change": "Updates text",
                        "setup_steps": [{"kind": "type", "control_id": 999, "text": "bad"}],
                    }
                ],
            }
        ),
        valid_control_ids={1, 2},
    )
    assert len(ok.plans) == 1
    assert ok.plans[0].setup_steps == []


def test_api_integration_design_mismatch_disagreement_and_ai_failure_preserves_phase6(tmp_path: Path) -> None:
    page_html = b"""<!doctype html><html><head><title>Mini</title></head><body>
      <button id="dead" type="button">Dead action</button>
      <button id="ok" type="button" onclick="this.textContent='Clicked!'">Works action</button>
    </body></html>"""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page_html)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(page_html)

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        target_url = f"http://127.0.0.1:{port}/"
        png = _make_png_bytes(120, 80)
        headers = {"X-Access-Code": "code-123"}
        settings = Settings(access_code="code-123", allow_local=True, tmpdir=str(tmp_path))

        # 1. DesignMismatchError -> HTTP 422 sync, no repair retry, temp files cleaned
        mismatch_calls = 0

        async def mismatch_gen(model: str, contents: list[Any], max_tokens: int) -> str:
            nonlocal mismatch_calls
            mismatch_calls += 1
            return json.dumps(
                {
                    "design_matches_page": False,
                    "match_confidence": "high",
                    "mismatch_reason": "Different website entirely.",
                }
            )

        app_mismatch = create_app(
            settings,
            gemma_factory=lambda _a, _s: GemmaClient(
                api_key="test-key-1234567890", retry_delay_s=0, generate_fn=mismatch_gen
            ),
        )
        with TestClient(app_mismatch) as client:
            resp = client.post(
                "/scan",
                headers=headers,
                data={"url": target_url},
                files=[("image", ("wrong.png", png, "image/png"))],
            )
            assert resp.status_code == 422
            assert resp.json()["error"]["code"] == "design_mismatch"
            assert mismatch_calls == 1  # ZERO repair retries on explicit mismatch
            uia_dir = tmp_path / "uiautopsy"
            assert not uia_dir.exists() or list(uia_dir.iterdir()) == []

        # 2. Disagreement preserves deterministic_verdict + sets needs_review=True;
        #    and AI failure on second control keeps Phase 6 result completely usable.
        async def mixed_gen(model: str, contents: list[Any], max_tokens: int) -> str:
            prompt_text = str(contents[0])
            if "diagnostic planner" in prompt_text:
                return json.dumps({"design_matches_page": True, "match_confidence": "high", "plans": [], "missing": []})
            if "Dead action" in prompt_text:
                return json.dumps(
                    {
                        "explanation": "Button could trigger an invisible analytics call.",
                        "agrees_with_deterministic": False,
                        "suggested_status": "unclear",
                        "disagreement_reason": "No visual change does not prove analytics failed.",
                    }
                )
            raise _FakeHttpError(503, "503 UNAVAILABLE")

        app_mixed = create_app(
            settings,
            gemma_factory=lambda _a, _s: GemmaClient(
                api_key="test-key-1234567890", max_retries=0, retry_delay_s=0, generate_fn=mixed_gen
            ),
        )
        with TestClient(app_mixed) as client:
            scan_resp = client.post(
                "/scan",
                headers=headers,
                data={"url": target_url},
                files=[("image", ("mini.png", png, "image/png"))],
            )
            assert scan_resp.status_code == 200
            scan_data = scan_resp.json()
            assert scan_data["gemma_available"] is True

            create_resp = client.post(
                "/audits",
                headers=headers,
                json={
                    "scan_id": scan_data["scan_id"],
                    "control_ids": [c["id"] for c in scan_data["controls"]],
                    "analyze_with_ai": True,
                },
            )
            assert create_resp.status_code == 200
            audit_id = create_resp.json()["audit_id"]

            deadline = time.monotonic() + 45
            audit_body = None
            while time.monotonic() < deadline:
                poll = client.get(f"/audits/{audit_id}", headers=headers)
                assert poll.status_code == 200
                body = poll.json()
                if body["state"] == "done":
                    audit_body = body
                    break
                time.sleep(0.2)
            assert audit_body is not None

            by_name = {c["name"]: c["id"] for c in scan_data["controls"]}
            res_by_id = {r["control_id"]: r for r in audit_body["results"]}

            dead_res = res_by_id[by_name["Dead action"]]
            assert dead_res["deterministic_verdict"]["status"] == "broken"
            assert dead_res["status"] == "broken"  # NEVER overwritten by AI
            assert dead_res["decided_by"] == "code"
            assert dead_res["needs_review"] is True
            assert dead_res["ai_assessment"]["status"] == "completed"
            assert dead_res["ai_assessment"]["agrees_with_deterministic"] is False
            assert "analytics" in dead_res["ai_assessment"]["disagreement_reason"].lower()

            ok_res = res_by_id[by_name["Works action"]]
            assert ok_res["deterministic_verdict"]["status"] == "works"
            assert ok_res["status"] == "works"
            assert ok_res["ai_assessment"]["status"] == "error"
            assert ok_res["ai_assessment"]["error_code"] == "model_unavailable"

        # 3. Missing API key (gemma_factory returns None) keeps Phase 6 results usable
        app_nokey = create_app(settings, gemma_factory=lambda _a, _s: None)
        with TestClient(app_nokey) as client:
            # Async scan mismatch check also verify unavailable path works cleanly
            scan_resp = client.post(
                "/scan",
                headers=headers,
                data={"url": target_url},
                files=[("image", ("mini.png", png, "image/png"))],
            )
            assert scan_resp.status_code == 200
            scan_data = scan_resp.json()
            assert scan_data["gemma_available"] is False

            create_resp = client.post(
                "/audits",
                headers=headers,
                json={
                    "scan_id": scan_data["scan_id"],
                    "control_ids": [scan_data["controls"][0]["id"]],
                    "analyze_with_ai": True,
                },
            )
            audit_id = create_resp.json()["audit_id"]
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                poll = client.get(f"/audits/{audit_id}", headers=headers).json()
                if poll["state"] == "done":
                    assert poll["results"][0]["ai_assessment"]["status"] == "unavailable"
                    assert poll["results"][0]["deterministic_verdict"]["status"] == "broken"
                    break
                time.sleep(0.2)
            else:
                raise AssertionError("No-key audit timed out")

        # 4. Async POST /scans with DesignMismatchError sets state=failed + error_code=design_mismatch
        with TestClient(app_mismatch) as client:
            async_resp = client.post(
                "/scans",
                headers=headers,
                data={"url": target_url},
                files=[("image", ("wrong.png", png, "image/png"))],
            )
            assert async_resp.status_code == 200
            sid = async_resp.json()["scan_id"]
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                poll = client.get(f"/scans/{sid}", headers=headers).json()
                if poll["state"] == "failed":
                    assert poll["error_code"] == "design_mismatch"
                    break
                time.sleep(0.2)
            else:
                raise AssertionError("Async mismatch scan did not fail")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
