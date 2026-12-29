"""Scan endpoints: POST /scan (sync), POST /scans (async), GET /scans/{scan_id}."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from app.browser.run import BrowserManager
from app.config import MAX_IMAGE_BYTES, Settings
from app.deps import (
    AuthContext,
    assert_owner,
    require_read_auth,
    require_write_auth,
    resolve_requested_model,
)
from app.errors import ApiErrorException
from app.models import ScanJobStatus, ScanResponse
from app.services.scan_service import perform_scan, run_scan_job, validate_scan_inputs
from app.store import MemoryStore

router = APIRouter(tags=["scans"])


def _resolve_gemma_client(
    request: Request,
    auth: AuthContext,
    settings: Settings,
    model_override: str | None = None,
) -> Any:
    factory = getattr(request.app.state, "gemma_factory", None)
    if factory is None:
        return None
    effective_settings = (
        settings
        if not model_override or model_override == settings.gemma_model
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
    return factory(auth, effective_settings)


async def _collect_uploaded_images(
    image: UploadFile | None,
    images: list[UploadFile] | None,
) -> list[tuple[str | None, bytes]]:
    uploads: list[UploadFile] = []
    if image is not None:
        uploads.append(image)
    if images:
        uploads.extend(images)
    collected: list[tuple[str | None, bytes]] = []
    max_read = MAX_IMAGE_BYTES + 1
    for upload in uploads:
        data = await upload.read(max_read)
        if len(data) > MAX_IMAGE_BYTES:
            limit_mb = MAX_IMAGE_BYTES // (1024 * 1024)
            raise ApiErrorException(
                413,
                "file_too_large",
                f"Uploaded image exceeds the {limit_mb} MB limit.",
            )
        collected.append((upload.filename, data))
    return collected


@router.post("/scan", response_model=ScanResponse)
async def scan_sync(
    request: Request,
    url: str = Form(...),
    image: UploadFile | None = File(default=None),
    images: list[UploadFile] | None = File(default=None),
    requirements: str = Form(default=""),
    section: str = Form(default="full"),
    batch_offset: int = Form(default=0),
    auth: AuthContext = Depends(require_write_auth),
) -> ScanResponse:
    """Synchronous page scan, slice capture, control discovery, and optional Gemma planning."""
    settings: Settings = request.app.state.settings
    store: MemoryStore = request.app.state.store
    browser: BrowserManager = request.app.state.browser

    raw_images = await _collect_uploaded_images(image, images)
    safe_url, validated_images, cleaned_req, safe_section, safe_offset = validate_scan_inputs(
        url=url,
        raw_images=raw_images,
        requirements=requirements,
        section=section,
        batch_offset=batch_offset,
        allow_local=settings.allow_local,
    )
    model_override = resolve_requested_model(request, settings)
    scan_id = store.new_run_id()
    gemma_client = _resolve_gemma_client(request, auth, settings, model_override)
    return await perform_scan(
        scan_id=scan_id,
        url=safe_url,
        design_images=validated_images,
        requirements=cleaned_req,
        section=safe_section,
        batch_offset=safe_offset,
        owner_hash=auth.owner_hash,
        store=store,
        browser=browser,
        gemma_client=gemma_client,
        acquire_slot=True,
    )


@router.post("/scans", response_model=ScanJobStatus)
async def scan_async(
    request: Request,
    url: str = Form(...),
    image: UploadFile | None = File(default=None),
    images: list[UploadFile] | None = File(default=None),
    requirements: str = Form(default=""),
    section: str = Form(default="full"),
    batch_offset: int = Form(default=0),
    auth: AuthContext = Depends(require_write_auth),
) -> ScanJobStatus:
    """Start a background page scan job and return pollable ScanJobStatus."""
    settings: Settings = request.app.state.settings
    store: MemoryStore = request.app.state.store
    browser: BrowserManager = request.app.state.browser

    raw_images = await _collect_uploaded_images(image, images)
    safe_url, validated_images, cleaned_req, safe_section, safe_offset = validate_scan_inputs(
        url=url,
        raw_images=raw_images,
        requirements=requirements,
        section=section,
        batch_offset=batch_offset,
        allow_local=settings.allow_local,
    )

    model_override = resolve_requested_model(request, settings)
    scan_id = store.new_run_id()
    if not store.try_acquire_slot(scan_id):
        raise ApiErrorException(
            503,
            "busy",
            "Another scan, audit, or retest is already running. Please wait and try again.",
        )

    initial_status = ScanJobStatus(
        scan_id=scan_id,
        state="running",
        progress=10,
        stage=f"Validated URL and {len(validated_images)} design image(s) — starting browser...",
        waiting_for_gemma=False,
    )
    store.save_scan_job(initial_status, auth.owner_hash)
    gemma_client = _resolve_gemma_client(request, auth, settings, model_override)

    scan_tasks: dict[str, asyncio.Task[None]] = request.app.state.scan_tasks
    task = asyncio.create_task(
        run_scan_job(
            scan_id=scan_id,
            url=safe_url,
            design_images=validated_images,
            requirements=cleaned_req,
            section=safe_section,
            batch_offset=safe_offset,
            owner_hash=auth.owner_hash,
            store=store,
            browser=browser,
            gemma_client=gemma_client,
        )
    )
    scan_tasks[scan_id] = task
    task.add_done_callback(lambda _t, sid=scan_id: scan_tasks.pop(sid, None))
    return initial_status


@router.get("/scans/{scan_id}", response_model=ScanJobStatus)
async def get_scan_job(
    request: Request,
    scan_id: str,
    auth: AuthContext = Depends(require_read_auth),
) -> ScanJobStatus:
    """Return progress/result of an async scan job (owner-verified)."""
    store: MemoryStore = request.app.state.store
    entry = store.get_scan_job_with_owner(scan_id)
    if entry is None:
        raise ApiErrorException(404, "scan_not_found", "Scan job not found or expired.")
    status, owner_hash = entry
    assert_owner(auth, owner_hash)
    return status
