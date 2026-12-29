from __future__ import annotations

import io
from unittest.mock import patch

import pytest
from PIL import Image

from app.gemma.client import GemmaClient, GemmaUnavailableError
from app.models import Box, Control


def _img_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (20, 120, 220)).save(buf, format="PNG")
    return buf.getvalue()


def _ctrl() -> Control:
    return Control(id=1, role="button", name="Clear completed", box=Box(x=0, y=0, w=100, h=32), locator="#clear")


@pytest.mark.asyncio
async def test_gemma_client_rejects_gemini_models() -> None:
    with pytest.raises(ValueError):
        GemmaClient(api_key="fake", model="gemini-2.5-flash")


@pytest.mark.asyncio
async def test_gemma_understand_retries_429_and_repairs_bad_json() -> None:
    client = GemmaClient(api_key="fake-key", model="gemma-4-26b-a4b-it")
    calls = []
    waits = []

    def fake_call(contents, _max_output_tokens=1024):
        calls.append(len(contents))
        if len(calls) == 1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        if len(calls) == 2:
            return "not valid json at all"
        return '{"plans":[{"control_id":1,"purpose":"Clear done items","expected_change":"Completed items vanish","setup_steps":[],"risky":false}],"missing":["Export"]}'

    async def on_wait(w: bool) -> None:
        waits.append(w)

    with patch.object(client, "_call_sync", side_effect=fake_call), patch("app.gemma.client.RETRY_DELAYS", (0.01, 0.01, 0.01)):
        plans, missing = await client.understand(
            design_image_bytes=_img_bytes(),
            page_screenshot_bytes=_img_bytes(),
            controls=[_ctrl()],
            on_wait=on_wait,
        )

    assert len(calls) == 3  # 1 failed 429 + 1 bad JSON + 1 repair
    assert True in waits
    assert plans[0].expected_change == "Completed items vanish"
    assert missing == ["Export"]


def test_gemma_client_uses_fast_minimal_thinking_config() -> None:
    client = GemmaClient(api_key="fake-key", model="gemma-4-26b-a4b-it")
    cfg = client._build_config(256)
    assert cfg.max_output_tokens == 256
    assert cfg.temperature == 0.0
    assert cfg.thinking_config is not None
    assert str(cfg.thinking_config.thinking_level).endswith("MINIMAL")


@pytest.mark.asyncio
async def test_gemma_judge_exhausted_503_raises_unavailable() -> None:
    client = GemmaClient(api_key="fake-key", model="gemma-4-31b-it")

    def always_503(_contents, _max_output_tokens=1024):
        raise RuntimeError("503 Service Unavailable")

    with patch.object(client, "_call_sync", side_effect=always_503), patch("app.gemma.client.RETRY_DELAYS", (0.01, 0.01)):
        with pytest.raises(GemmaUnavailableError):
            await client.judge(
                control_name="Dark mode",
                control_role="button",
                expected_change="Theme switches to dark",
                before_image_bytes=_img_bytes(),
                after_image_bytes=_img_bytes(),
                diffs=["bodyClass changed"],
            )
