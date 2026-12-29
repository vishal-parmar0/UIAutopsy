"""Audit endpoints: create, poll, cancel, retest, and protected evidence image serving."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from app.browser.run import BrowserManager
from app.config import MAX_CONTROLS, Settings
from app.deps import (
    AuthContext,
    assert_owner,
    require_read_auth,
    require_write_auth,
    resolve_requested_model,
)
from app.errors import ApiErrorException
from app.judge.rules import build_fallback_plan
from app.judge.verdict import compute_audit_totals, format_audit_summary
from app.models import (
    Audit,
    AuditCreateRequest,
    ControlRetestRequest,
    Plan,
)
from app.services.audit_service import (
    _merge_plan_with_overrides,
    retest_single_control,
    run_audit_task,
)
from app.store import MemoryStore

router = APIRouter(tags=["audits"])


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


@router.post("/audits")
async def create_audit(
    request: Request,
    payload: AuditCreateRequest,
    auth: AuthContext = Depends(require_write_auth),
) -> dict[str, str]:
    """Create and launch a background isolated control-testing audit."""
    settings: Settings = request.app.state.settings
    store: MemoryStore = request.app.state.store
    browser: BrowserManager = request.app.state.browser

    scan_record = store.get_scan_record(payload.scan_id)
    if scan_record is None:
        # Phase 0 Decision #3: standardize scan_not_found on HTTP 404.
        raise ApiErrorException(404, "scan_not_found", "Scan not found or expired.")
    assert_owner(auth, scan_record.owner_hash)

    controls_by_id = {ctrl.id: ctrl for ctrl in scan_record.scan.controls}
    deduped_ids = list(dict.fromkeys(payload.control_ids))
    if len(deduped_ids) > MAX_CONTROLS:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"At most {MAX_CONTROLS} controls can be audited in one batch.",
        )

    for cid in deduped_ids:
        if cid not in controls_by_id:
            raise ApiErrorException(422, "invalid_data", f"Unknown control_id: {cid}.")

    for key, steps in payload.setup_steps_overrides.items():
        if not key.isdigit() or int(key) not in controls_by_id:
            raise ApiErrorException(
                422,
                "invalid_data",
                f"setup_steps_overrides references unknown control_id: {key!r}.",
            )
        for step in steps:
            if step.control_id not in controls_by_id:
                raise ApiErrorException(
                    422,
                    "invalid_data",
                    f"Unknown setup step control_id: {step.control_id}.",
                )

    audit_id = store.new_run_id()
    if not store.try_acquire_slot(audit_id):
        raise ApiErrorException(
            503,
            "busy",
            "Another scan, audit, or retest is already running. Please wait and try again.",
        )

    base_plans = {p.control_id: p for p in scan_record.scan.plans}
    plans_by_id: dict[int, Plan] = {}
    for ctrl in scan_record.scan.controls:
        key = str(ctrl.id)
        plans_by_id[ctrl.id] = _merge_plan_with_overrides(
            ctrl,
            base_plans.get(ctrl.id, build_fallback_plan(ctrl)),
            purpose_override=payload.purpose_overrides.get(key),
            expected_override=payload.expected_overrides.get(key),
            setup_steps_override=payload.setup_steps_overrides.get(key),
        )

    selected_controls = [controls_by_id[cid] for cid in deduped_ids]
    model_override = resolve_requested_model(request, settings)
    gemma_client = (
        _resolve_gemma_client(request, auth, settings, model_override)
        if payload.analyze_with_ai
        else None
    )
    ai_total = len(selected_controls) if (payload.analyze_with_ai and gemma_client is not None) else 0

    initial_totals = compute_audit_totals(
        len(scan_record.scan.controls),
        [],
        list(scan_record.scan.missing),
    )
    initial_audit = Audit(
        id=audit_id,
        url=scan_record.scan.url,
        state="queued",
        done=0,
        total=len(selected_controls),
        ai_done=0,
        ai_total=ai_total,
        ai_stage="pending" if ai_total else ("skipped" if not payload.analyze_with_ai else "unavailable"),
        message="Audit queued...",
        results=[],
        totals=initial_totals,
        missing=list(scan_record.scan.missing),
        controls=list(scan_record.scan.controls),
        plans=[plans_by_id[c.id] for c in scan_record.scan.controls],
        waiting_for_gemma=False,
    )
    store.save_audit(initial_audit, payload.scan_id, auth.owner_hash)

    audit_tasks: dict[str, asyncio.Task[None]] = request.app.state.audit_tasks
    cancelled_audits: set[str] = request.app.state.cancelled_audits
    task = asyncio.create_task(
        run_audit_task(
            audit_id=audit_id,
            scan_id=payload.scan_id,
            owner_hash=auth.owner_hash,
            selected_controls=selected_controls,
            plans_by_id=plans_by_id,
            all_controls_by_id=controls_by_id,
            url=scan_record.scan.url,
            found_count=len(scan_record.scan.controls),
            missing_items=list(scan_record.scan.missing),
            store=store,
            browser=browser,
            cancelled_audits=cancelled_audits,
            gemma_client=gemma_client,
            analyze_with_ai=payload.analyze_with_ai,
        )
    )
    audit_tasks[audit_id] = task
    task.add_done_callback(lambda _t, aid=audit_id: audit_tasks.pop(aid, None))
    return {"audit_id": audit_id}


@router.get("/audits/{audit_id}", response_model=Audit)
async def get_audit(
    request: Request,
    audit_id: str,
    auth: AuthContext = Depends(require_read_auth),
) -> Audit:
    """Return audit status, deterministic results, AI assessments, and honest totals."""
    store: MemoryStore = request.app.state.store
    record = store.get_audit_record(audit_id)
    if record is None:
        raise ApiErrorException(404, "not_found", "Audit not found or expired.")
    assert_owner(auth, record.owner_hash)
    return record.audit


@router.post("/audits/{audit_id}/cancel", response_model=Audit)
async def cancel_audit(
    request: Request,
    audit_id: str,
    auth: AuthContext = Depends(require_write_auth),
) -> Audit:
    """Cancel an active audit while preserving partial deterministic results."""
    store: MemoryStore = request.app.state.store
    record = store.get_audit_record(audit_id)
    if record is None:
        raise ApiErrorException(404, "not_found", "Audit not found or expired.")
    assert_owner(auth, record.owner_hash)

    if record.audit.state in {"done", "failed"}:
        return record.audit

    cancelled_audits: set[str] = request.app.state.cancelled_audits
    audit_tasks: dict[str, asyncio.Task[None]] = request.app.state.audit_tasks
    cancelled_audits.add(audit_id)

    task = audit_tasks.get(audit_id)
    if task is not None and not task.done():
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=2.5)
        except TimeoutError:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass

    latest = store.get_audit_record(audit_id)
    if latest is None:
        raise ApiErrorException(404, "not_found", "Audit not found or expired.")
    if latest.audit.state not in {"done", "failed"}:
        totals = compute_audit_totals(len(latest.audit.controls), latest.audit.results, latest.audit.missing)
        updated = latest.audit.model_copy(
            update={
                "state": "done",
                "totals": totals,
                "ai_stage": "cancelled",
                "waiting_for_gemma": False,
                "message": format_audit_summary(
                    totals, cancelled=True, total_selected=latest.audit.total
                ),
            }
        )
        store.save_audit(updated, latest.scan_id, latest.owner_hash)
        store.release_slot(audit_id)
        return updated
    return latest.audit


@router.post("/audits/{audit_id}/retest", response_model=Audit)
async def retest_control(
    request: Request,
    audit_id: str,
    payload: ControlRetestRequest,
    auth: AuthContext = Depends(require_write_auth),
) -> Audit:
    """Re-test one control in an isolated context with optional plan overrides (90 s cap)."""
    settings: Settings = request.app.state.settings
    store: MemoryStore = request.app.state.store
    browser: BrowserManager = request.app.state.browser

    record = store.get_audit_record(audit_id)
    if record is None:
        raise ApiErrorException(404, "not_found", "Audit not found or expired.")
    assert_owner(auth, record.owner_hash)

    model_override = resolve_requested_model(request, settings)
    gemma_client = (
        _resolve_gemma_client(request, auth, settings, model_override)
        if payload.analyze_with_ai
        else None
    )
    return await retest_single_control(
        audit_id=audit_id,
        control_id=payload.control_id,
        purpose=payload.purpose,
        expected_change=payload.expected_change,
        setup_steps=payload.setup_steps,
        analyze_with_ai=payload.analyze_with_ai,
        store=store,
        browser=browser,
        gemma_client=gemma_client,
    )


@router.get("/audits/{run_id}/images/{name}")
async def get_evidence_image(
    request: Request,
    run_id: str,
    name: str,
    auth: AuthContext = Depends(require_read_auth),
) -> FileResponse:
    """Serve a protected scan slice or audit before/after PNG/JPEG image."""
    store: MemoryStore = request.app.state.store
    owner_hash = store.get_run_owner(run_id)
    if owner_hash is None:
        raise ApiErrorException(404, "not_found", "Evidence image not found or expired.")
    assert_owner(auth, owner_hash)

    path = store.get_run_file_path(run_id, name)
    if path is None:
        raise ApiErrorException(404, "not_found", "Evidence image not found or expired.")

    media_type = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    return FileResponse(
        path=path,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=3600"},
    )
