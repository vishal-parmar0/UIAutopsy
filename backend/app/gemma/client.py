from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

from google import genai
from google.genai import types

from app.browser.state import resize_image_for_model
from app.config import ALLOWED_GEMMA_MODELS, DEFAULT_GEMMA_MODEL
from app.gemma.parse import (
    DesignMismatchError,
    JudgePayload,
    ModelParseError,
    parse_fix_reply,
    parse_judge_reply,
    parse_understand_reply,
)
from app.gemma.prompts import (
    build_chat_text,
    build_fix_text,
    build_judge_text,
    build_repair_prompt,
    build_understand_text,
)
from app.judge.rules import build_fallback_plan
from app.models import Control, FixResponse, Plan

logger = logging.getLogger(__name__)

RETRY_DELAYS = (0.6, 1.4, 2.5)
REQUEST_TIMEOUT_MS = 20000
MODEL_IMAGE_MAX_WIDTH = 768
MODEL_IMAGE_QUALITY = 72


class GemmaUnavailableError(RuntimeError):
    """Raised when Gemma 4 cannot be reached or exhausts retries."""


class GemmaQuotaError(GemmaUnavailableError):
    """Raised when the Gemma 4 API quota is exhausted."""


class GemmaInvalidKeyError(GemmaUnavailableError):
    """Raised when a visitor's Gemma API key is rejected by Google."""


class GemmaClient:
    """Thin wrapper over google-genai restricted strictly to Gemma 4 models."""

    def __init__(self, api_key: str, model: str = DEFAULT_GEMMA_MODEL) -> None:
        if model not in ALLOWED_GEMMA_MODELS:
            raise ValueError(
                f"Model '{model}' is forbidden. Only {', '.join(ALLOWED_GEMMA_MODELS)} are allowed."
            )
        self.model = model
        self._active_model = model
        self.last_model_used = model
        self._api_key = api_key
        self._client = (
            genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
            )
            if api_key
            else None
        )

    @property
    def configured(self) -> bool:
        return self._client is not None

    def _is_invalid_key(self, exc: Exception) -> bool:
        msg = str(exc).lower()
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if code in {401, 403}:
            return True
        return any(
            tok in msg
            for tok in ("api_key_invalid", "api key not valid", "invalid api key", "permission_denied", "unauthenticated")
        )

    def _is_quota_error(self, exc: Exception) -> bool:
        msg = str(exc).lower()
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if code == 429:
            return True
        return any(
            tok in msg
            for tok in ("429", "quota", "resource_exhausted", "rate limit", "billing")
        )

    def _is_retryable(self, exc: Exception) -> bool:
        if self._is_invalid_key(exc):
            return False
        msg = str(exc).lower()
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if code in {429, 503, 504}:
            return True
        return any(
            tok in msg
            for tok in (
                "429",
                "503",
                "504",
                "rate limit",
                "resource_exhausted",
                "unavailable",
                "deadline",
                "timeout",
                "timed out",
                "connection reset",
            )
        )

    def _is_server_overload(self, exc: Exception) -> bool:
        if self._is_invalid_key(exc) or self._is_quota_error(exc):
            return False
        msg = str(exc).lower()
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if code in {503, 504}:
            return True
        return any(tok in msg for tok in ("503", "504", "unavailable", "deadline", "timeout", "timed out"))

    def _build_config(self, max_output_tokens: int) -> types.GenerateContentConfig:
        kwargs: dict = {
            "temperature": 0.0,
            "max_output_tokens": max_output_tokens,
        }
        # Disable unnecessary thinking tokens on Gemma 4 for much faster replies.
        if hasattr(types, "ThinkingConfig") and hasattr(types, "ThinkingLevel"):
            kwargs["thinking_config"] = types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.MINIMAL
            )
        return types.GenerateContentConfig(**kwargs)

    def _call_sync(self, contents: list, max_output_tokens: int = 1024) -> str:
        assert self._client is not None
        response = self._client.models.generate_content(
            model=self._active_model,
            contents=contents,
            config=self._build_config(max_output_tokens),
        )
        return response.text or ""

    async def _generate_with_retry(
        self,
        contents: list,
        *,
        max_output_tokens: int = 1024,
        on_wait: Callable[[bool], Awaitable[None]] | None = None,
    ) -> str:
        if not self._client:
            raise GemmaUnavailableError("GEMINI_API_KEY is not configured on the server.")

        # Strictly Gemma 4 only: try the selected model first, then fail over to the
        # other allowed Gemma 4 model on temporary 503/504 overload.
        fallback_models = [m for m in ALLOWED_GEMMA_MODELS if m != self.model]
        candidates = [self.model, *fallback_models]
        last_err: Exception | None = None
        # Keep total wait snappy during Google capacity spikes (2 tries on primary, 1 on backup).
        per_model_delays = [RETRY_DELAYS[:1], ()] if len(RETRY_DELAYS) >= 1 else [(), ()]

        try:
            for model_idx, model_name in enumerate(candidates):
                self._active_model = model_name
                delays = per_model_delays[model_idx] if model_idx < len(per_model_delays) else ()
                max_attempts = len(delays) + 1
                for attempt in range(max_attempts):
                    try:
                        if (model_idx > 0 or attempt > 0) and on_wait:
                            await on_wait(True)
                        text = await asyncio.to_thread(self._call_sync, contents, max_output_tokens)
                        self.last_model_used = model_name
                        if on_wait:
                            await on_wait(False)
                        if model_idx > 0:
                            logger.info("Gemma 4 failover succeeded using %s.", model_name)
                        return text
                    except Exception as exc:
                        last_err = exc
                        if self._is_invalid_key(exc):
                            break
                        if not self._is_retryable(exc) or attempt >= len(delays):
                            break
                        logger.warning(
                            "Gemma 4 (%s) request failed (attempt %d/%d, retryable); waiting %.1fs.",
                            model_name,
                            attempt + 1,
                            max_attempts,
                            delays[attempt],
                        )
                        if on_wait:
                            await on_wait(True)
                        await asyncio.sleep(delays[attempt])
                if last_err is not None and not self._is_server_overload(last_err):
                    break
        finally:
            self._active_model = self.model

        if on_wait:
            await on_wait(False)
        if last_err is not None and self._is_invalid_key(last_err):
            raise GemmaInvalidKeyError("Gemma API key was rejected by Google.")
        if last_err is not None and self._is_quota_error(last_err):
            raise GemmaQuotaError("Gemma 4 API quota finished.")
        err_msg = str(last_err or "")
        if "503" in err_msg or "unavailable" in err_msg.lower():
            raise GemmaUnavailableError(
                "Both Gemma 4 models (26b & 31b) returned 503 Service Unavailable (high demand on Google's servers)."
            )
        if "504" in err_msg or "deadline" in err_msg.lower() or "timeout" in err_msg.lower():
            raise GemmaUnavailableError(
                "Both Gemma 4 models (26b & 31b) timed out (504 Gateway Timeout on Google's servers)."
            )
        raise GemmaUnavailableError(f"Gemma 4 unavailable: {type(last_err).__name__}")

    async def understand(
        self,
        *,
        design_image_bytes: bytes | None = None,
        design_images_bytes: list[bytes] | None = None,
        page_screenshot_bytes: bytes | None = None,
        page_screenshots: list[tuple[str, bytes]] | None = None,
        controls: list[Control],
        requirements: str = "",
        on_wait: Callable[[bool], Awaitable[None]] | None = None,
    ) -> tuple[list[Plan], list[str]]:
        if not controls:
            return [], []

        if not self.configured:
            raise GemmaUnavailableError("GEMINI_API_KEY is not configured on the server.")

        design_list = list(design_images_bytes or [])
        if not design_list and design_image_bytes is not None:
            design_list = [design_image_bytes]
        if not design_list:
            raise ValueError("At least one design reference image is required.")

        slice_list = list(page_screenshots or [])
        if not slice_list and page_screenshot_bytes is not None:
            slice_list = [("Top", page_screenshot_bytes)]

        prompt = build_understand_text(controls, requirements)
        contents: list = [prompt]

        total_designs = len(design_list[:5])
        for idx, raw_design in enumerate(design_list[:5], start=1):
            design_small, design_mime = resize_image_for_model(
                raw_design, max_width=MODEL_IMAGE_MAX_WIDTH, quality=MODEL_IMAGE_QUALITY
            )
            contents.append(f"Design reference image {idx} of {total_designs} (data only):")
            contents.append(types.Part.from_bytes(data=design_small, mime_type=design_mime))

        total_slices = len(slice_list[:3])
        for idx, (label, raw_slice) in enumerate(slice_list[:3], start=1):
            page_small, page_mime = resize_image_for_model(
                raw_slice, max_width=MODEL_IMAGE_MAX_WIDTH, quality=MODEL_IMAGE_QUALITY
            )
            contents.append(f"Live page screenshot slice {idx} of {total_slices} — {label} (data only):")
            contents.append(types.Part.from_bytes(data=page_small, mime_type=page_mime))

        raw = await self._generate_with_retry(contents, max_output_tokens=2200, on_wait=on_wait)
        try:
            return parse_understand_reply(raw, controls)
        except DesignMismatchError:
            raise
        except ModelParseError as exc:
            repair = build_repair_prompt(
                raw,
                str(exc),
                '{"design_matches_page":true,"match_confidence":"high","mismatch_reason":"","plans":[{"control_id":1,"purpose":"","expected_change":"","setup_steps":[],"risky":false}],"missing":[""]}',
            )
            repaired = await self._generate_with_retry([repair], max_output_tokens=2200, on_wait=on_wait)
            try:
                return parse_understand_reply(repaired, controls)
            except DesignMismatchError:
                raise
            except ModelParseError:
                logger.warning("Gemma 4 understand repair failed; using fallback plans.")
                return [build_fallback_plan(c) for c in controls], []

    async def judge(
        self,
        *,
        control_name: str,
        control_role: str,
        expected_change: str,
        before_image_bytes: bytes,
        after_image_bytes: bytes,
        diffs: list[str],
        setup_summary: str = "",
        control_purpose: str = "",
        on_wait: Callable[[bool], Awaitable[None]] | None = None,
    ) -> JudgePayload:
        if not self.configured:
            raise GemmaUnavailableError("GEMINI_API_KEY is not configured on the server.")

        before_small, before_mime = resize_image_for_model(
            before_image_bytes, max_width=MODEL_IMAGE_MAX_WIDTH, quality=MODEL_IMAGE_QUALITY
        )
        after_small, after_mime = resize_image_for_model(
            after_image_bytes, max_width=MODEL_IMAGE_MAX_WIDTH, quality=MODEL_IMAGE_QUALITY
        )
        prompt = build_judge_text(
            control_name=control_name,
            control_role=control_role,
            expected_change=expected_change,
            diffs=diffs,
            setup_summary=setup_summary,
            control_purpose=control_purpose,
        )
        contents = [
            prompt,
            "BEFORE screenshot (data only):",
            types.Part.from_bytes(data=before_small, mime_type=before_mime),
            "AFTER screenshot (data only):",
            types.Part.from_bytes(data=after_small, mime_type=after_mime),
        ]

        raw = await self._generate_with_retry(contents, max_output_tokens=256, on_wait=on_wait)
        try:
            return parse_judge_reply(raw)
        except ModelParseError as exc:
            repair = build_repair_prompt(
                raw,
                str(exc),
                '{"answer":"matches"|"does_not_match"|"unsure","reason":"one sentence"}',
            )
            repaired = await self._generate_with_retry([repair], max_output_tokens=256, on_wait=on_wait)
            try:
                return parse_judge_reply(repaired)
            except ModelParseError:
                return JudgePayload(
                    answer="unsure",
                    reason="AI reply could not be validated after one repair attempt.",
                )

    async def suggest_fix(
        self,
        *,
        mode: str,
        target_url: str,
        issues: list[dict],
        note: str,
        images: list[tuple[str, bytes]],
        code_snippets: list[tuple[str, str]],
        valid_control_ids: set[int] | None = None,
        on_wait: Callable[[bool], Awaitable[None]] | None = None,
    ) -> FixResponse:
        if not self.configured:
            raise GemmaUnavailableError("GEMINI_API_KEY is not configured on the server.")

        prompt = build_fix_text(
            mode=mode,
            target_url=target_url,
            issues=issues,
            note=note,
            code_snippets=code_snippets,
        )
        contents: list = [prompt]
        for label, raw_bytes in images[:4]:
            small, mime = resize_image_for_model(
                raw_bytes, max_width=MODEL_IMAGE_MAX_WIDTH, quality=MODEL_IMAGE_QUALITY
            )
            contents.append(f"Image ({label}, data only):")
            contents.append(types.Part.from_bytes(data=small, mime_type=mime))

        raw = await self._generate_with_retry(contents, max_output_tokens=1400, on_wait=on_wait)
        has_code = len(code_snippets) > 0
        try:
            likely, suggested, copy_prompt, groups, is_guess = parse_fix_reply(
                raw, valid_control_ids, has_source_code=has_code
            )
        except ModelParseError as exc:
            repair = build_repair_prompt(
                raw,
                str(exc),
                '{"likely_cause":"","suggested_change":"","copy_prompt":"","grouped_issues":[{"group_title":"","control_ids":[1],"summary":""}]}',
            )
            repaired = await self._generate_with_retry([repair], max_output_tokens=1400, on_wait=on_wait)
            try:
                likely, suggested, copy_prompt, groups, is_guess = parse_fix_reply(
                    repaired, valid_control_ids, has_source_code=has_code
                )
            except ModelParseError:
                raise GemmaUnavailableError("Gemma 4 returned an unreadable fix reply twice.")

        return FixResponse(
            likely_cause=likely,
            suggested_change=suggested,
            copy_prompt=copy_prompt,
            grouped_issues=groups,
            cause_is_guess=is_guess,
            model=self.model,
        )

    async def chat(
        self,
        *,
        message: str,
        history: list[dict],
        context_summary: dict | None = None,
        images: list[tuple[str, bytes]] | None = None,
        code_snippets: list[tuple[str, str]] | None = None,
        on_wait: Callable[[bool], Awaitable[None]] | None = None,
    ) -> str:
        if not self.configured:
            raise GemmaUnavailableError("GEMINI_API_KEY is not configured on the server.")

        prompt = build_chat_text(
            message=message,
            history=history,
            context_summary=context_summary,
            code_snippets=code_snippets or [],
        )
        contents: list = [prompt]
        for label, raw_bytes in (images or [])[:4]:
            small, mime = resize_image_for_model(
                raw_bytes, max_width=MODEL_IMAGE_MAX_WIDTH, quality=MODEL_IMAGE_QUALITY
            )
            contents.append(f"Image ({label}, data only):")
            contents.append(types.Part.from_bytes(data=small, mime_type=mime))

        raw = await self._generate_with_retry(contents, max_output_tokens=700, on_wait=on_wait)
        clean = (raw or "").strip()
        if not clean:
            return "Gemma 4 returned an empty reply. Please try asking again."
        return clean[:4000]
