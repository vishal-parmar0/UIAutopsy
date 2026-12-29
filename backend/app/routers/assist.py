"""AI assistance endpoints: POST /fixes and POST /chat (Phase 10, Gemma 4 only)."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from app.config import (
    MAX_CHAT_MESSAGE_LENGTH,
    MAX_CODE_FILE_BYTES,
    MAX_CODE_FILES,
    MAX_EXTRA_IMAGES,
    MAX_IMAGE_BYTES,
    MAX_MODEL_IMAGES,
    MAX_NOTE_LENGTH,
    Settings,
)
from app.deps import AuthContext, assert_owner, require_write_auth, resolve_requested_model
from app.errors import ApiErrorException
from app.gemma import (
    GemmaInvalidKeyError,
    GemmaQuotaError,
    GemmaTimeoutError,
    GemmaUnavailableError,
)
from app.models import ChatResponse, FixResponse
from app.services.uploads import validate_code_files, validate_image_upload
from app.store import MemoryStore

logger = logging.getLogger("uiautopsy.assist")
router = APIRouter(tags=["assist"])

_VALID_FIX_MODES = frozenset({"single", "all_broken", "general"})
_VALID_CHAT_ROLES = frozenset({"user", "assistant"})


def _resolve_gemma_client(
    request: Request,
    auth: AuthContext,
    settings: Settings,
    model_override: str,
) -> Any:
    factory = getattr(request.app.state, "gemma_factory", None)
    if factory is None:
        return None
    effective = (
        settings
        if model_override == settings.gemma_model
        else Settings(
            gemini_api_key=settings.gemini_api_key,
            gemma_model=model_override,
            access_code=settings.access_code,
            frontend_origins=settings.frontend_origins,
            allow_local=settings.allow_local,
            port=settings.port,
            tmpdir=settings.tmpdir,
            trust_proxy_headers=settings.trust_proxy_headers,
            rate_limit_requests=settings.rate_limit_requests,
            rate_limit_window_seconds=settings.rate_limit_window_seconds,
            run_ttl_seconds=settings.run_ttl_seconds,
            require_https_for_byok=settings.require_https_for_byok,
        )
    )
    return factory(auth, effective)


def _map_gemma_error(exc: Exception) -> ApiErrorException:
    if isinstance(exc, GemmaInvalidKeyError):
        return ApiErrorException(401, "invalid_key", exc.message)
    if isinstance(exc, GemmaQuotaError):
        return ApiErrorException(429, "quota_finished", exc.message)
    if isinstance(exc, GemmaTimeoutError):
        return ApiErrorException(503, "timeout", exc.message)
    if isinstance(exc, GemmaUnavailableError):
        return ApiErrorException(503, "model_unavailable", exc.message)
    logger.warning("Unexpected Gemma error in assist route (%s)", type(exc).__name__)
    return ApiErrorException(503, "model_unavailable", "Gemma 4 service is currently unavailable.")


async def _read_bounded_attachments(
    images: list[UploadFile] | None,
    code_files: list[UploadFile] | None,
) -> tuple[list[tuple[str, bytes]], list[tuple[str, str]]]:
    img_uploads = images or []
    code_uploads = code_files or []
    if len(img_uploads) > MAX_EXTRA_IMAGES:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"At most {MAX_EXTRA_IMAGES} image attachments are allowed.",
        )
    if len(code_uploads) > MAX_CODE_FILES:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"At most {MAX_CODE_FILES} code files are allowed.",
        )

    validated_images: list[tuple[str, bytes]] = []
    for up in img_uploads:
        data = await up.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise ApiErrorException(
                413,
                "file_too_large",
                f"Image attachment exceeds the {MAX_IMAGE_BYTES // (1024 * 1024)} MB limit.",
            )
        checked = validate_image_upload(data, up.filename, max_bytes=MAX_IMAGE_BYTES)
        validated_images.append((f"User image ({checked.filename}):", checked.data))

    raw_code: list[tuple[str | None, bytes]] = []
    for up in code_uploads:
        data = await up.read(MAX_CODE_FILE_BYTES + 1)
        if len(data) > MAX_CODE_FILE_BYTES:
            raise ApiErrorException(
                413,
                "file_too_large",
                f"Code file exceeds the {MAX_CODE_FILE_BYTES // 1024} KB limit.",
            )
        raw_code.append((up.filename, data))
    checked_code = validate_code_files(raw_code, max_count=MAX_CODE_FILES, max_each_bytes=MAX_CODE_FILE_BYTES)
    return validated_images, [(f.filename, f.content) for f in checked_code]


def _parse_control_ids_json(raw: str) -> list[int]:
    try:
        parsed = json.loads(raw or "[]")
    except json.JSONDecodeError as exc:
        raise ApiErrorException(422, "invalid_data", "control_ids must be a valid JSON integer array.") from exc
    if not isinstance(parsed, list):
        raise ApiErrorException(422, "invalid_data", "control_ids must be a JSON array.")
    ids: list[int] = []
    for item in parsed:
        if not isinstance(item, int) or isinstance(item, bool) or item < 1:
            raise ApiErrorException(422, "invalid_data", "control_ids must contain positive integers.")
        if item not in ids:
            ids.append(item)
    return ids


def _parse_chat_history_json(raw: str) -> list[dict[str, str]]:
    try:
        parsed = json.loads(raw or "[]")
    except json.JSONDecodeError as exc:
        raise ApiErrorException(422, "invalid_data", "history must be valid JSON.") from exc
    if not isinstance(parsed, list):
        raise ApiErrorException(422, "invalid_data", "history must be a JSON array.")
    turns: list[dict[str, str]] = []
    for item in parsed:
        if not isinstance(item, dict):
            raise ApiErrorException(422, "invalid_data", "Each history entry must be a JSON object.")
        role = item.get("role")
        text = item.get("text")
        if role not in _VALID_CHAT_ROLES or not isinstance(text, str):
            raise ApiErrorException(
                422,
                "invalid_data",
                "Each history entry must have role 'user'|'assistant' and string 'text'.",
            )
        cleaned = text.strip()
        if cleaned:
            turns.append({"role": role, "text": cleaned[:MAX_CHAT_MESSAGE_LENGTH]})
    return turns[-8:]


@router.post("/fixes", response_model=FixResponse)
async def generate_fixes(
    request: Request,
    mode: str = Form(...),
    audit_id: str | None = Form(default=None),
    control_ids: str = Form(default="[]"),
    note: str = Form(default=""),
    images: list[UploadFile] | None = File(default=None),
    code_files: list[UploadFile] | None = File(default=None),
    auth: AuthContext = Depends(require_write_auth),
) -> FixResponse:
    """Generate structured Gemma 4 fix suggestions grounded in audit evidence."""
    settings: Settings = request.app.state.settings
    store: MemoryStore = request.app.state.store

    cleaned_mode = (mode or "").strip().lower()
    if cleaned_mode not in _VALID_FIX_MODES:
        raise ApiErrorException(
            422,
            "invalid_data",
            "mode must be one of 'single', 'all_broken', or 'general'.",
        )
    cleaned_note = (note or "").strip()
    if len(cleaned_note) > MAX_NOTE_LENGTH:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"note exceeds {MAX_NOTE_LENGTH} characters.",
        )

    requested_ids = _parse_control_ids_json(control_ids)
    user_images, code_snippets = await _read_bounded_attachments(images, code_files)
    model_override = resolve_requested_model(request, settings)
    gemma_client = _resolve_gemma_client(request, auth, settings, model_override)

    target_url = ""
    issues: list[dict[str, Any]] = []
    valid_control_ids: set[int] = set()
    evidence_images: list[tuple[str, bytes]] = []

    if audit_id and audit_id.strip():
        rec = store.get_audit_record(audit_id.strip())
        if rec is None:
            raise ApiErrorException(404, "not_found", "Audit not found or expired.")
        assert_owner(auth, rec.owner_hash)
        target_url = rec.audit.url
        controls_by_id = {c.id: c for c in rec.audit.controls}
        plans_by_id = {p.control_id: p for p in rec.audit.plans}
        valid_control_ids = set(controls_by_id.keys())

        selected_results = rec.audit.results
        if cleaned_mode == "single" and requested_ids:
            selected_results = [r for r in rec.audit.results if r.control_id in requested_ids]
        elif cleaned_mode == "all_broken":
            selected_results = [r for r in rec.audit.results if r.deterministic_verdict.status == "broken"]
        elif requested_ids:
            selected_results = [r for r in rec.audit.results if r.control_id in requested_ids]

        for r in selected_results[:30]:
            ctrl = controls_by_id.get(r.control_id)
            plan = plans_by_id.get(r.control_id)
            issues.append(
                {
                    "control_id": r.control_id,
                    "name": ctrl.name if ctrl else f"Control #{r.control_id}",
                    "role": ctrl.role if ctrl else "control",
                    "deterministic_status": r.deterministic_verdict.status,
                    "reason": r.deterministic_verdict.reason,
                    "expected_change": plan.expected_change if plan else "",
                    "diffs": r.diffs[:12],
                    "errors": r.errors[:6],
                }
            )
            if len(user_images) + len(evidence_images) < MAX_MODEL_IMAGES:
                if r.before_image and len(user_images) + len(evidence_images) < MAX_MODEL_IMAGES:
                    p = store.get_run_file_path(rec.audit.id, r.before_image)
                    if p is not None:
                        evidence_images.append((f"Control #{r.control_id} BEFORE:", p.read_bytes()))
                if r.after_image and len(user_images) + len(evidence_images) < MAX_MODEL_IMAGES:
                    p = store.get_run_file_path(rec.audit.id, r.after_image)
                    if p is not None:
                        evidence_images.append((f"Control #{r.control_id} AFTER:", p.read_bytes()))

    if gemma_client is None:
        raise ApiErrorException(
            503,
            "model_unavailable",
            "Gemma 4 is not configured for this request. Provide your Gemma API key or set GEMINI_API_KEY.",
        )

    combined_images = [*user_images, *evidence_images][:MAX_MODEL_IMAGES]
    try:
        return await gemma_client.suggest_fix(
            mode=cleaned_mode,
            target_url=target_url,
            issues=issues,
            note=cleaned_note,
            images=combined_images,
            code_snippets=code_snippets,
            valid_control_ids=valid_control_ids,
        )
    except Exception as exc:
        raise _map_gemma_error(exc) from exc


@router.post("/chat", response_model=ChatResponse)
async def contextual_chat(
    request: Request,
    message: str = Form(...),
    history: str = Form(default="[]"),
    audit_id: str | None = Form(default=None),
    scan_id: str | None = Form(default=None),
    selected_control_id: str | None = Form(default=None),
    images: list[UploadFile] | None = File(default=None),
    code_files: list[UploadFile] | None = File(default=None),
    auth: AuthContext = Depends(require_write_auth),
) -> ChatResponse:
    """Contextual Gemma 4 chat grounded in verified audit/scan records and optional files."""
    settings: Settings = request.app.state.settings
    store: MemoryStore = request.app.state.store

    cleaned_msg = (message or "").strip()
    if not cleaned_msg:
        raise ApiErrorException(400, "bad_input", "Message cannot be empty.")
    if len(cleaned_msg) > MAX_CHAT_MESSAGE_LENGTH:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"message exceeds {MAX_CHAT_MESSAGE_LENGTH} characters.",
        )

    parsed_history = _parse_chat_history_json(history)
    selected_cid: int | None = None
    if selected_control_id and selected_control_id.strip():
        raw_cid = selected_control_id.strip()
        if not raw_cid.isdigit() or int(raw_cid) < 1:
            raise ApiErrorException(422, "invalid_data", "selected_control_id must be a positive integer.")
        selected_cid = int(raw_cid)

    user_images, code_snippets = await _read_bounded_attachments(images, code_files)
    model_override = resolve_requested_model(request, settings)
    gemma_client = _resolve_gemma_client(request, auth, settings, model_override)

    context_summary: dict[str, Any] | None = None
    evidence_images: list[tuple[str, bytes]] = []
    used_context = False

    if audit_id and audit_id.strip():
        rec = store.get_audit_record(audit_id.strip())
        if rec is None:
            raise ApiErrorException(404, "not_found", "Audit not found or expired.")
        assert_owner(auth, rec.owner_hash)
        used_context = True
        controls_by_id = {c.id: c for c in rec.audit.controls}
        context_summary = {
            "type": "audit",
            "url": rec.audit.url,
            "message": rec.audit.message,
            "totals": rec.audit.totals.model_dump(),
            "results": [
                {
                    "control_id": r.control_id,
                    "name": controls_by_id[r.control_id].name if r.control_id in controls_by_id else f"#{r.control_id}",
                    "deterministic_status": r.deterministic_verdict.status,
                    "reason": r.deterministic_verdict.reason,
                    "diffs": r.diffs[:6],
                    "errors": r.errors[:3],
                }
                for r in rec.audit.results[:20]
            ],
        }
        if selected_cid is not None:
            match = next((r for r in rec.audit.results if r.control_id == selected_cid), None)
            if match is not None:
                context_summary["selected_control_id"] = selected_cid
                for label, name in (("Selected BEFORE:", match.before_image), ("Selected AFTER:", match.after_image)):
                    if name and len(user_images) + len(evidence_images) < MAX_MODEL_IMAGES:
                        p = store.get_run_file_path(rec.audit.id, name)
                        if p is not None:
                            evidence_images.append((label, p.read_bytes()))
    elif scan_id and scan_id.strip():
        srec = store.get_scan_record(scan_id.strip())
        if srec is None:
            raise ApiErrorException(404, "scan_not_found", "Scan not found or expired.")
        assert_owner(auth, srec.owner_hash)
        used_context = True
        context_summary = {
            "type": "scan",
            "url": srec.scan.url,
            "page_title": srec.scan.page_title,
            "controls": [
                {"id": c.id, "role": c.role, "name": c.name, "disabled": c.disabled}
                for c in srec.scan.controls[:25]
            ],
        }
        if srec.scan.screenshot_image and len(user_images) < MAX_MODEL_IMAGES:
            p = store.get_run_file_path(srec.scan.scan_id, srec.scan.screenshot_image)
            if p is not None:
                evidence_images.append(("Scan snapshot:", p.read_bytes()))

    if gemma_client is None:
        raise ApiErrorException(
            503,
            "model_unavailable",
            "Gemma 4 is not configured for this request. Provide your Gemma API key or set GEMINI_API_KEY.",
        )

    combined_images = [*user_images, *evidence_images][:MAX_MODEL_IMAGES]
    try:
        reply, used_model = await gemma_client.chat(
            message=cleaned_msg,
            history=parsed_history,
            context_summary=context_summary,
            images=combined_images,
            code_snippets=code_snippets,
        )
    except Exception as exc:
        raise _map_gemma_error(exc) from exc

    return ChatResponse(reply=reply, model=used_model, used_context=used_context)
