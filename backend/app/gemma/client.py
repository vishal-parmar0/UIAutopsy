"""Google Gemma 4 client wrapper using google-genai==3.12.0 (no Gemini or third-party models)."""

from __future__ import annotations

import asyncio
import io
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from google import genai
from google.genai import types
from PIL import Image

from app.config import (
    ALLOWED_GEMMA_MODELS,
    DEFAULT_GEMMA_MODEL,
    MAX_CHAT_REPLY_LENGTH,
    MAX_MODEL_IMAGES,
    MODEL_IMAGE_MAX_WIDTH,
    MODEL_IMAGE_QUALITY,
    REQUEST_TIMEOUT_MS,
    Settings,
)
from app.gemma.parse import (
    DesignMismatchError,
    GemmaParseError,
    UnderstandPayload,
    parse_ai_assessment_reply,
    parse_fix_reply,
    parse_understand_reply,
)
from app.gemma.prompts import (
    build_ai_assessment_prompt,
    build_chat_prompt,
    build_fix_prompt,
    build_repair_prompt,
    build_understand_prompt,
)
from app.models import AIAssessment, AuditResult, Control, FixResponse, Plan

logger = logging.getLogger("uiautopsy.gemma")

GenerateFn = Callable[[str, list[Any], int], Awaitable[str]]


class GemmaError(RuntimeError):
    """Base structured Gemma 4 client exception (never includes API keys)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class GemmaInvalidKeyError(GemmaError):
    def __init__(self, message: str = "Invalid Gemma API key or unauthorized model access.") -> None:
        super().__init__("invalid_key", message)


class GemmaQuotaError(GemmaError):
    def __init__(self, message: str = "Gemma 4 API quota or rate limit exceeded.") -> None:
        super().__init__("quota_finished", message)


class GemmaTimeoutError(GemmaError):
    def __init__(self, message: str = "Gemma 4 request timed out.") -> None:
        super().__init__("timeout", message)


class GemmaUnavailableError(GemmaError):
    def __init__(self, message: str = "Gemma 4 model service is currently unavailable.") -> None:
        super().__init__("model_unavailable", message)


def resize_image_for_model(
    data: bytes,
    *,
    max_width: int = MODEL_IMAGE_MAX_WIDTH,
    quality: int = MODEL_IMAGE_QUALITY,
) -> bytes:
    """Compress screenshots/uploads to <=768px wide JPEG before sending to Gemma 4 vision."""
    if not data:
        return b""
    with Image.open(io.BytesIO(data)) as img:
        rgb = img.convert("RGB")
        if rgb.width > max_width:
            ratio = max_width / float(rgb.width)
            new_h = max(1, int(round(rgb.height * ratio)))
            rgb = rgb.resize((max_width, new_h), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        rgb.save(out, format="JPEG", quality=quality, optimize=True)
        return out.getvalue()


def _extract_status_code(exc: Exception) -> int | None:
    for attr in ("code", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
    msg = str(exc)
    for status in (401, 403, 429, 503, 504):
        if f" {status} " in f" {msg} " or f"status={status}" in msg or f"{status}_" in msg:
            return status
    return None


def _is_timeout_exc(exc: Exception) -> bool:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return True
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    return "timeout" in name or "deadline_exceeded" in msg or "timed out" in msg


def _sibling_gemma_model(model: str) -> str | None:
    for candidate in ALLOWED_GEMMA_MODELS:
        if candidate != model:
            return candidate
    return None


class GemmaClient:
    """Async Gemma 4 API client strictly enforcing ALLOWED_GEMMA_MODELS."""

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_GEMMA_MODEL,
        *,
        timeout_ms: int = REQUEST_TIMEOUT_MS,
        max_retries: int = 1,
        retry_delay_s: float = 0.6,
        on_wait: Callable[[bool], None] | None = None,
        generate_fn: GenerateFn | None = None,
    ) -> None:
        if model not in ALLOWED_GEMMA_MODELS:
            allowed = ", ".join(ALLOWED_GEMMA_MODELS)
            raise ValueError(
                f"Unsupported model {model!r}. Only Gemma 4 models are allowed: {allowed}."
            )
        if not api_key or len(api_key.strip()) < 10:
            raise ValueError("A valid Gemma API key is required.")
        self._api_key = api_key.strip()
        self.model = model
        self.timeout_ms = timeout_ms
        self.max_retries = max(0, max_retries)
        self.retry_delay_s = max(0.0, retry_delay_s)
        self._on_wait = on_wait
        self._generate_fn = generate_fn
        self._sdk_client: genai.Client | None = None

    def __repr__(self) -> str:
        return f"GemmaClient(model={self.model!r})"

    def _get_sdk_client(self) -> genai.Client:
        if self._sdk_client is None:
            self._sdk_client = genai.Client(
                api_key=self._api_key,
                http_options=types.HttpOptions(timeout=self.timeout_ms),
            )
        return self._sdk_client

    async def _call_single_model(self, model: str, contents: list[Any], max_output_tokens: int) -> str:
        if self._generate_fn is not None:
            return await self._generate_fn(model, contents, max_output_tokens)

        client = self._get_sdk_client()
        config = types.GenerateContentConfig(
            temperature=0.0,
            max_output_tokens=max_output_tokens,
            thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.MINIMAL),
        )

        def _invoke() -> str:
            resp = client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
            return str(getattr(resp, "text", "") or "")

        return await asyncio.wait_for(
            asyncio.to_thread(_invoke),
            timeout=(self.timeout_ms / 1000.0) + 2.0,
        )

    async def _generate_with_policy(
        self,
        contents: list[Any],
        *,
        max_output_tokens: int,
    ) -> tuple[str, str]:
        """Execute call with bounded retries and sibling Gemma 4 failover on 503/504 ONLY."""
        models_to_try = [self.model]
        sibling = _sibling_gemma_model(self.model)
        if sibling is not None:
            models_to_try.append(sibling)

        last_err: Exception | None = None
        for model_idx, candidate in enumerate(models_to_try):
            for attempt in range(self.max_retries + 1):
                try:
                    if self._on_wait is not None and (attempt > 0 or model_idx > 0):
                        self._on_wait(True)
                    text = await self._call_single_model(candidate, contents, max_output_tokens)
                    if self._on_wait is not None:
                        self._on_wait(False)
                    return text, candidate
                except asyncio.CancelledError:
                    if self._on_wait is not None:
                        self._on_wait(False)
                    raise
                except Exception as exc:
                    if self._on_wait is not None:
                        self._on_wait(False)
                    last_err = exc
                    status = _extract_status_code(exc)
                    if status in {401, 403}:
                        raise GemmaInvalidKeyError() from exc
                    if status == 429:
                        raise GemmaQuotaError() from exc
                    if status in {503, 504}:
                        if attempt < self.max_retries:
                            await asyncio.sleep(self.retry_delay_s * (attempt + 1))
                            continue
                        # Allow failover ONLY to the sibling approved Gemma 4 model on 503/504.
                        break
                    if _is_timeout_exc(exc):
                        if attempt < self.max_retries:
                            await asyncio.sleep(self.retry_delay_s * (attempt + 1))
                            continue
                        raise GemmaTimeoutError() from exc
                    logger.warning("Gemma 4 request failed (%s)", type(exc).__name__)
                    raise GemmaUnavailableError() from exc

        if last_err is not None and _extract_status_code(last_err) not in {503, 504} and _is_timeout_exc(last_err):
            raise GemmaTimeoutError() from last_err
        raise GemmaUnavailableError(
            "Both approved Gemma 4 models returned temporary unavailability errors (503/504)."
        )

    def _to_image_part(self, label: str, image_bytes: bytes) -> list[Any]:
        jpeg = resize_image_for_model(image_bytes)
        if not jpeg:
            return []
        return [
            label,
            types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"),
        ]

    async def understand(
        self,
        *,
        controls: list[Control],
        design_images: list[tuple[str, bytes]],
        page_slices: list[tuple[str, bytes]],
        requirements: str = "",
    ) -> UnderstandPayload:
        """Analyze design vs live page slices and plan expected behavior for each control."""
        valid_ids = {c.id for c in controls}
        prompt = build_understand_prompt(
            controls=controls,
            requirements=requirements,
            design_count=len(design_images),
            slice_labels=[label for label, _ in page_slices],
        )
        contents: list[Any] = [prompt]
        for idx, (name, data) in enumerate(design_images[:5], start=1):
            contents.extend(self._to_image_part(f"Design reference #{idx} ({name}):", data))
        for label, data in page_slices[:3]:
            contents.extend(self._to_image_part(f"Live page slice ({label}):", data))

        raw_text, _used_model = await self._generate_with_policy(contents, max_output_tokens=2200)
        try:
            return parse_understand_reply(raw_text, valid_ids)
        except DesignMismatchError:
            # Never perform a JSON repair retry on an explicit design mismatch.
            raise
        except GemmaParseError:
            repair_prompt = build_repair_prompt(
                raw_text,
                '{"design_matches_page": bool, "match_confidence": "high|medium|low", '
                '"mismatch_reason": str, "plans": [...], "missing": [...]}',
            )
            repaired_text, _ = await self._generate_with_policy(
                [repair_prompt], max_output_tokens=1800
            )
            return parse_understand_reply(repaired_text, valid_ids)

    async def analyze_control_evidence(
        self,
        *,
        control: Control,
        plan: Plan,
        result: AuditResult,
        before_png: bytes | None,
        after_png: bytes | None,
    ) -> AIAssessment:
        """Explain and review Phase 6 evidence separately from deterministic_verdict."""
        has_before = bool(before_png)
        has_after = bool(after_png)
        prompt = build_ai_assessment_prompt(
            control=control,
            plan=plan,
            result=result,
            has_before_image=has_before,
            has_after_image=has_after,
        )
        contents: list[Any] = [prompt]
        if before_png:
            contents.extend(self._to_image_part("BEFORE interaction screenshot (data only):", before_png))
        if after_png:
            contents.extend(self._to_image_part("AFTER interaction screenshot (data only):", after_png))

        raw_text, used_model = await self._generate_with_policy(contents, max_output_tokens=900)
        try:
            assessment = parse_ai_assessment_reply(
                raw_text,
                deterministic_status=result.deterministic_verdict.status,
                model=used_model,
            )
        except GemmaParseError:
            repair_prompt = build_repair_prompt(
                raw_text,
                '{"explanation": str, "what_happened": str, "why_verdict": str, '
                '"potential_issue": str, "suggested_fix": str, "technical_guidance": str, '
                '"uncertainty": str, "agrees_with_deterministic": bool, '
                '"suggested_status": "works|broken|unclear|not_found", "disagreement_reason": str}',
            )
            repaired_text, used_model = await self._generate_with_policy(
                [repair_prompt], max_output_tokens=900
            )
            assessment = parse_ai_assessment_reply(
                repaired_text,
                deterministic_status=result.deterministic_verdict.status,
                model=used_model,
            )

        if (not has_before or not has_after) and "screenshot" not in assessment.uncertainty.lower():
            note = "Screenshot evidence was partially or fully unavailable; analysis relied on structured DOM/event evidence."
            joined_uncertainty = f"{assessment.uncertainty} {note}".strip()
            assessment = assessment.model_copy(update={"uncertainty": joined_uncertainty})

        return assessment

    async def suggest_fix(
        self,
        *,
        mode: str,
        target_url: str,
        issues: list[dict[str, Any]],
        note: str,
        images: list[tuple[str, bytes]],
        code_snippets: list[tuple[str, str]],
        valid_control_ids: set[int],
    ) -> FixResponse:
        """Generate structured fix recommendations grounded in evidence and optional attachments."""
        capped_images = images[:MAX_MODEL_IMAGES]
        prompt = build_fix_prompt(
            mode=mode,
            target_url=target_url,
            issues=issues,
            note=note,
            code_snippets=code_snippets,
            has_images=bool(capped_images),
            valid_control_ids=sorted(valid_control_ids),
        )
        contents: list[Any] = [prompt]
        for label, data in capped_images:
            contents.extend(self._to_image_part(label, data))

        raw_text, used_model = await self._generate_with_policy(contents, max_output_tokens=1400)
        try:
            return parse_fix_reply(
                raw_text,
                valid_control_ids=valid_control_ids,
                has_code_snippets=bool(code_snippets),
                model=used_model,
            )
        except GemmaParseError:
            repair_prompt = build_repair_prompt(
                raw_text,
                '{"likely_cause": str, "suggested_change": str, "copy_prompt": str, '
                '"grouped_issues": [{"group_title": str, "control_ids": [int], "summary": str}], '
                '"cause_is_guess": bool}',
            )
            repaired_text, used_model = await self._generate_with_policy(
                [repair_prompt], max_output_tokens=1400
            )
            try:
                return parse_fix_reply(
                    repaired_text,
                    valid_control_ids=valid_control_ids,
                    has_code_snippets=bool(code_snippets),
                    model=used_model,
                )
            except GemmaParseError as exc:
                raise GemmaUnavailableError(
                    "Gemma 4 returned malformed fix guidance twice. Please try again."
                ) from exc

    async def chat(
        self,
        *,
        message: str,
        history: list[dict[str, str]],
        context_summary: dict[str, Any] | None,
        images: list[tuple[str, bytes]],
        code_snippets: list[tuple[str, str]],
    ) -> tuple[str, str]:
        """Answer contextual UI audit questions using Gemma 4 only (reply <= 4000 chars)."""
        capped_images = images[:MAX_MODEL_IMAGES]
        prompt = build_chat_prompt(
            message=message,
            history=history,
            context_summary=context_summary,
            code_snippets=code_snippets,
            has_images=bool(capped_images),
        )
        contents: list[Any] = [prompt]
        for label, data in capped_images:
            contents.extend(self._to_image_part(label, data))

        raw_text, used_model = await self._generate_with_policy(contents, max_output_tokens=700)
        reply = (raw_text or "").strip()
        if not reply:
            return "Gemma 4 returned an empty reply. Please rephrase or try again.", used_model
        return reply[:MAX_CHAT_REPLY_LENGTH], used_model


def default_gemma_factory(auth: Any, settings: Settings) -> GemmaClient | None:
    """Resolve request-scoped BYOK client (never falling back to server key) or server client."""
    if getattr(auth, "mode", None) == "user_key":
        user_key = getattr(auth, "gemma_key", None)
        if not user_key:
            return None
        return GemmaClient(api_key=user_key, model=settings.gemma_model)
    if settings.gemini_api_key:
        return GemmaClient(api_key=settings.gemini_api_key, model=settings.gemma_model)
    return None
