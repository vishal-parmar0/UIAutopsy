from __future__ import annotations

import asyncio
import io
import json
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, UnidentifiedImageError

from app.browser.run import BrowserManager, ControlRunEvidence
from app.browser.state import draw_numbered_overlays
from app.config import (
    ALLOWED_CODE_EXTENSIONS,
    AUDIT_TIMEOUT_SECONDS,
    MAX_CODE_FILE_BYTES,
    MAX_DESIGN_IMAGES,
    MAX_FIX_CODE_FILES,
    MAX_FIX_IMAGES,
    MAX_IMAGE_BYTES,
    MAX_REQUIREMENTS_CHARS,
    MAX_TOTAL_DESIGN_BYTES,
    Settings,
    load_settings,
)
from app.gemma.client import (
    GemmaClient,
    GemmaInvalidKeyError,
    GemmaQuotaError,
    GemmaUnavailableError,
)
from app.gemma.parse import DesignMismatchError
from app.judge.rules import (
    build_code_expected_no_change_result,
    build_code_no_response_result,
    build_code_unclear_result,
    build_fallback_plan,
    compute_totals,
    evaluate_code_evidence_match,
    expects_no_change,
)
from app.judge.verdict import resolve_judgement
from app.models import (
    Audit,
    AuditCreateRequest,
    AuditCreateResponse,
    ChatResponse,
    Control,
    ControlRetestRequest,
    FixResponse,
    PageSlice,
    Plan,
    Result,
    ScanJobStatus,
    ScanResponse,
)
from app.security import (
    RateLimiter,
    URLBlockedError,
    check_access_password,
    check_owner_hash,
    compute_owner_hash,
    validate_url,
)
from app.store import AuditRecord, MemoryStore, ScanRecord


@dataclass(frozen=True)
class AuthContext:
    mode: Literal["code", "user_key"]
    owner_hash: str
    client_ip: str
    user_api_key: str | None = field(default=None, repr=False)

load_dotenv()
logger = logging.getLogger("uiautopsy")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def _validate_image_upload(data: bytes) -> str:
    if not data:
        raise HTTPException(status_code=400, detail=("bad_input", "Design image is empty."))
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=("file_too_large", "Design image exceeds the 5 MB limit."),
        )
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = (img.format or "").upper()
            img.verify()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=422,
            detail=("invalid_data", "Design image must be a valid PNG or JPEG file."),
        )
    if fmt == "PNG":
        return "png"
    if fmt in {"JPEG", "JPG"}:
        return "jpeg"
    raise HTTPException(
        status_code=422,
        detail=("invalid_data", "Design image must be a PNG or JPEG file."),
    )


def _format_setup_summary(plan: Plan, controls_by_id: dict[int, Control]) -> str:
    if not plan.setup_steps:
        return ""
    parts: list[str] = []
    for step in plan.setup_steps:
        target = controls_by_id.get(step.control_id)
        name = target.name if target else f"#{step.control_id}"
        if step.kind == "type":
            parts.append(f"typed '{step.text or ''}' into '{name}'")
        else:
            parts.append(f"clicked '{name}'")
    return "; ".join(parts)


def _extract_evidence_logs(
    ev: ControlRunEvidence,
    ctrl: Control,
    plan: Plan,
    controls_by_id: dict[int, Control],
) -> tuple[list[str], list[str], list[str]]:
    actions: list[str] = []
    for idx, step in enumerate(plan.setup_steps, start=1):
        target = controls_by_id.get(step.control_id)
        name = target.name if target else f"#{step.control_id}"
        if step.kind == "type":
            actions.append(f"Setup {idx}: typed '{step.text or ''}' into '{name}'")
        else:
            actions.append(f"Setup {idx}: clicked '{name}'")
    if ev.target_is_textbox:
        actions.append(f"Typed sample text and pressed Enter on '{ctrl.name}'")
    elif ev.clicked:
        actions.append(f"Clicked {ctrl.role} '{ctrl.name}'")
    else:
        actions.append(f"Attempted interaction with {ctrl.role} '{ctrl.name}'")

    errors: list[str] = []
    if ev.error:
        errors.append(ev.error)
    if ev.after_state:
        for e in ev.after_state.console_errors[:10]:
            errors.append(f"console error: {e[:220]}")
        for e in ev.after_state.page_errors[:10]:
            errors.append(f"page error: {e[:220]}")
    if ev.blocked_request:
        errors.append("Outbound request blocked by SSRF security check.")
    if ev.unclear_reason and ev.unclear_reason not in errors:
        errors.append(ev.unclear_reason)

    diffs = [str(d)[:260] for d in ev.diffs[:20]]
    return actions[:16], diffs, errors[:20]


async def _evaluate_single_control(
    *,
    audit_id: str,
    scan: ScanRecord,
    ctrl: Control,
    plan: Plan,
    controls_by_id: dict[int, Control],
    store: MemoryStore,
    browser: BrowserManager,
    gemma: GemmaClient,
    set_waiting=None,
) -> Result:
    setup_summary = _format_setup_summary(plan, controls_by_id)

    def save_pair(ev: ControlRunEvidence) -> tuple[str | None, str | None]:
        b_name = store.save_image(audit_id, ev.before_image, "png") if ev.before_image else None
        a_name = store.save_image(audit_id, ev.after_image, "png") if ev.after_image else None
        return b_name, a_name

    sample_text = "sample query" if "search" in ctrl.name.lower() else "UIAutopsy sample"
    ev1 = await browser.test_control_once(
        scan.url,
        ctrl,
        plan.setup_steps,
        controls_by_id,
        sample_text=sample_text,
    )

    # Case 1: click/setup/timeout/blocked/external -> Unclear (code)
    if ev1.unclear_reason:
        b_img, a_img = save_pair(ev1)
        res = build_code_unclear_result(ctrl, plan, ev1.unclear_reason, tries=1)
        res.before_image = b_img
        res.after_image = a_img
        res.actions_log, res.diffs, res.errors = _extract_evidence_logs(ev1, ctrl, plan, controls_by_id)
        return res

    # Case 2: No observable change -> repeat once in fresh context
    if not ev1.diffs:
        ev2 = await browser.test_control_once(
            scan.url,
            ctrl,
            plan.setup_steps,
            controls_by_id,
            sample_text=sample_text,
        )
        if ev2.unclear_reason:
            b_img, a_img = save_pair(ev2)
            res = build_code_unclear_result(ctrl, plan, ev2.unclear_reason, tries=2)
            res.before_image = b_img
            res.after_image = a_img
            res.actions_log, res.diffs, res.errors = _extract_evidence_logs(ev2, ctrl, plan, controls_by_id)
            return res
        if not ev2.diffs:
            chosen = ev2 if ev2.before_image else ev1
            b_img, a_img = save_pair(chosen)
            if expects_no_change(plan.expected_change):
                no_diff_note = [
                    "No observable DOM, URL, storage, or style changes occurred after clicking (confirmed on repeat in a fresh browser context)."
                ]
                if gemma.configured and chosen.before_image and chosen.after_image:
                    try:
                        j_nc = await gemma.judge(
                            control_name=ctrl.name,
                            control_role=ctrl.role,
                            expected_change=plan.expected_change,
                            before_image_bytes=chosen.before_image,
                            after_image_bytes=chosen.after_image,
                            diffs=no_diff_note,
                            setup_summary=setup_summary,
                            control_purpose=plan.purpose,
                            on_wait=set_waiting,
                        )
                        status_nc, reason_nc, _ = resolve_judgement(j_nc.answer, j_nc.reason)
                        actions_log, _diffs_list, errors_list = _extract_evidence_logs(chosen, ctrl, plan, controls_by_id)
                        return Result(
                            control_id=ctrl.id,
                            status=status_nc,
                            decided_by="ai",
                            reason=reason_nc,
                            before_image=b_img,
                            after_image=a_img,
                            tries=2,
                            control_name=ctrl.name,
                            control_role=ctrl.role,
                            expected_change=plan.expected_change,
                            actions_log=actions_log,
                            diffs=no_diff_note,
                            errors=errors_list,
                        )
                    except GemmaInvalidKeyError:
                        res = build_code_unclear_result(
                            ctrl,
                            plan,
                            "Your Gemma API key was rejected by Google. No fallback key was used.",
                            tries=2,
                        )
                        res.before_image = b_img
                        res.after_image = a_img
                        res.actions_log, _d, res.errors = _extract_evidence_logs(chosen, ctrl, plan, controls_by_id)
                        res.diffs = no_diff_note
                        return res
                    except GemmaQuotaError:
                        res = build_code_unclear_result(
                            ctrl,
                            plan,
                            "Gemma 4 API quota finished. Wait for it to reset or use your own Gemma API key.",
                            tries=2,
                        )
                        res.before_image = b_img
                        res.after_image = a_img
                        res.actions_log, _d, res.errors = _extract_evidence_logs(chosen, ctrl, plan, controls_by_id)
                        res.diffs = no_diff_note
                        return res
                    except GemmaUnavailableError:
                        pass
                res = build_code_expected_no_change_result(ctrl, plan, tries=2)
                res.before_image = b_img
                res.after_image = a_img
                res.actions_log, res.diffs, res.errors = _extract_evidence_logs(chosen, ctrl, plan, controls_by_id)
                res.diffs = no_diff_note
                return res

            # Live-filter case: typing/setup already changed the page before the click
            # (e.g. instant search filtering on input), so clicking again added no new diff.
            if plan.setup_steps and chosen.setup_diffs:
                setup_before_bytes = chosen.initial_image or chosen.before_image
                setup_after_bytes = chosen.after_image
                combined_diffs = [
                    *(f"[During setup before click] {d}" for d in chosen.setup_diffs[:10]),
                    "Clicking the button afterwards caused no additional change beyond the setup state.",
                ]
                sb_img = (
                    store.save_image(audit_id, setup_before_bytes, "png")
                    if setup_before_bytes
                    else b_img
                )
                actions_log, _d, errors_list = _extract_evidence_logs(chosen, ctrl, plan, controls_by_id)
                if gemma.configured and setup_before_bytes and setup_after_bytes:
                    try:
                        j_lf = await gemma.judge(
                            control_name=ctrl.name,
                            control_role=ctrl.role,
                            expected_change=plan.expected_change,
                            before_image_bytes=setup_before_bytes,
                            after_image_bytes=setup_after_bytes,
                            diffs=combined_diffs,
                            setup_summary=setup_summary,
                            control_purpose=plan.purpose,
                            on_wait=set_waiting,
                        )
                        status_lf, reason_lf, _ = resolve_judgement(j_lf.answer, j_lf.reason)
                        return Result(
                            control_id=ctrl.id,
                            status=status_lf,
                            decided_by="ai",
                            reason=reason_lf,
                            before_image=sb_img,
                            after_image=a_img,
                            tries=2,
                            control_name=ctrl.name,
                            control_role=ctrl.role,
                            expected_change=plan.expected_change,
                            actions_log=actions_log,
                            diffs=combined_diffs,
                            errors=errors_list,
                        )
                    except GemmaInvalidKeyError:
                        res = build_code_unclear_result(
                            ctrl,
                            plan,
                            "Your Gemma API key was rejected by Google. No fallback key was used.",
                            tries=2,
                        )
                        res.before_image = sb_img
                        res.after_image = a_img
                        res.actions_log, res.diffs, res.errors = actions_log, combined_diffs, errors_list
                        return res
                    except GemmaQuotaError:
                        res = build_code_unclear_result(
                            ctrl,
                            plan,
                            "Gemma 4 API quota finished. Wait for it to reset or use your own Gemma API key.",
                            tries=2,
                        )
                        res.before_image = sb_img
                        res.after_image = a_img
                        res.actions_log, res.diffs, res.errors = actions_log, combined_diffs, errors_list
                        return res
                    except GemmaUnavailableError:
                        pass

                res = build_code_unclear_result(
                    ctrl,
                    plan,
                    "Setup step(s) already updated the page (for example, live filtering while typing), so clicking produced no extra change. Gemma 4 was unavailable to confirm whether the final result matches your expectation.",
                    tries=2,
                )
                res.before_image = sb_img
                res.after_image = a_img
                res.actions_log, res.diffs, res.errors = actions_log, combined_diffs, errors_list
                return res

            res = build_code_no_response_result(ctrl, plan, tries=2)
            res.before_image = b_img
            res.after_image = a_img
            res.actions_log, res.diffs, res.errors = _extract_evidence_logs(chosen, ctrl, plan, controls_by_id)
            return res
        ev1 = ev2

    # Case 3: Something changed -> ask Gemma 4 to judge
    b_img, a_img = save_pair(ev1)
    active_ev = ev1
    if not ev1.before_image or not ev1.after_image:
        res = build_code_unclear_result(
            ctrl, plan, "Missing screenshot evidence after clicking.", tries=1
        )
        res.before_image = b_img
        res.after_image = a_img
        res.actions_log, res.diffs, res.errors = _extract_evidence_logs(ev1, ctrl, plan, controls_by_id)
        return res

    if not gemma.configured:
        res = build_code_unclear_result(
            ctrl,
            plan,
            "Page changed, but GEMMA is not configured on this server to judge whether it matches.",
            tries=1,
        )
        res.before_image = b_img
        res.after_image = a_img
        res.actions_log, res.diffs, res.errors = _extract_evidence_logs(ev1, ctrl, plan, controls_by_id)
        return res

    try:
        j1 = await gemma.judge(
            control_name=ctrl.name,
            control_role=ctrl.role,
            expected_change=plan.expected_change,
            before_image_bytes=ev1.before_image,
            after_image_bytes=ev1.after_image,
            diffs=ev1.diffs,
            setup_summary=setup_summary,
            control_purpose=plan.purpose,
            on_wait=set_waiting,
        )
    except GemmaInvalidKeyError:
        res = build_code_unclear_result(
            ctrl,
            plan,
            "Your Gemma API key was rejected by Google. No fallback key was used.",
            tries=1,
        )
        res.before_image = b_img
        res.after_image = a_img
        res.actions_log, res.diffs, res.errors = _extract_evidence_logs(ev1, ctrl, plan, controls_by_id)
        return res
    except GemmaQuotaError:
        res = build_code_unclear_result(
            ctrl,
            plan,
            "Gemma 4 API quota finished. Wait for it to reset or use your own Gemma API key.",
            tries=1,
        )
        res.before_image = b_img
        res.after_image = a_img
        res.actions_log, res.diffs, res.errors = _extract_evidence_logs(ev1, ctrl, plan, controls_by_id)
        return res
    except GemmaUnavailableError as exc:
        actions_log, diffs_list, errors_list = _extract_evidence_logs(ev1, ctrl, plan, controls_by_id)
        code_status, code_reason = evaluate_code_evidence_match(ctrl, plan, diffs_list, errors_list)
        if code_status in {"works", "broken"}:
            return Result(
                control_id=ctrl.id,
                status=code_status,
                decided_by="code",
                reason=code_reason,
                before_image=b_img,
                after_image=a_img,
                tries=1,
                control_name=ctrl.name,
                control_role=ctrl.role,
                expected_change=plan.expected_change,
                actions_log=actions_log,
                diffs=diffs_list,
                errors=errors_list,
            )
        detail = str(exc) or "Gemma 4 returned 503/504 (Google server overload)."
        res = build_code_unclear_result(
            ctrl,
            plan,
            f"The control responded and changed the page, but Gemma 4 could not complete its review ({detail}). Try Re-audit once Gemma 4 recovers.",
            tries=1,
        )
        res.before_image = b_img
        res.after_image = a_img
        res.actions_log, res.diffs, res.errors = actions_log, diffs_list, errors_list
        return res

    if j1.answer == "does_not_match":
        ev_rep = await browser.test_control_once(
            scan.url,
            ctrl,
            plan.setup_steps,
            controls_by_id,
            sample_text=sample_text,
        )
        if ev_rep.before_image and ev_rep.after_image and not ev_rep.unclear_reason and ev_rep.diffs:
            b_img, a_img = save_pair(ev_rep)
            active_ev = ev_rep
            try:
                j2 = await gemma.judge(
                    control_name=ctrl.name,
                    control_role=ctrl.role,
                    expected_change=plan.expected_change,
                    before_image_bytes=ev_rep.before_image,
                    after_image_bytes=ev_rep.after_image,
                    diffs=ev_rep.diffs,
                    setup_summary=setup_summary,
                    control_purpose=plan.purpose,
                    on_wait=set_waiting,
                )
                status, reason, tries = resolve_judgement(
                    j1.answer, j1.reason, j2.answer, j2.reason
                )
            except GemmaUnavailableError:
                status, reason, tries = resolve_judgement(j1.answer, j1.reason, None, None)
        elif ev_rep.before_image and ev_rep.after_image and not ev_rep.unclear_reason and not ev_rep.diffs:
            b_img, a_img = save_pair(ev_rep)
            res = build_code_no_response_result(ctrl, plan, tries=2)
            res.before_image = b_img
            res.after_image = a_img
            res.actions_log, res.diffs, res.errors = _extract_evidence_logs(ev_rep, ctrl, plan, controls_by_id)
            return res
        else:
            status, reason, tries = resolve_judgement(j1.answer, j1.reason, None, None)
    else:
        status, reason, tries = resolve_judgement(j1.answer, j1.reason)

    actions_log, diffs_list, errors_list = _extract_evidence_logs(active_ev, ctrl, plan, controls_by_id)
    return Result(
        control_id=ctrl.id,
        status=status,
        decided_by="ai",
        reason=reason,
        before_image=b_img,
        after_image=a_img,
        tries=tries,
        control_name=ctrl.name,
        control_role=ctrl.role,
        expected_change=plan.expected_change,
        actions_log=actions_log,
        diffs=diffs_list,
        errors=errors_list,
    )


async def _run_audit_task(
    *,
    audit_id: str,
    scan: ScanRecord,
    selected_ids: list[int],
    plans_override: list[Plan] | None = None,
    store: MemoryStore,
    browser: BrowserManager,
    gemma: GemmaClient,
    is_cancelled=None,
) -> None:
    controls_by_id = {c.id: c for c in scan.controls}
    effective_plans = plans_override if plans_override is not None else scan.plans
    plans_by_id = {p.control_id: p for p in effective_plans}
    selected_controls = [controls_by_id[cid] for cid in selected_ids if cid in controls_by_id]
    total = len(selected_controls)
    skipped = max(0, len(scan.controls) - total)

    async def set_waiting(waiting: bool) -> None:
        store.update_audit(
            audit_id,
            lambda a: setattr(a, "waiting_for_gemma", waiting),
        )

    def append_result(res: Result, done_count: int) -> None:
        def _upd(a: Audit) -> None:
            a.results.append(res)
            a.done = done_count
            a.totals = compute_totals(
                found=len(scan.controls),
                tested=len(a.results),
                skipped=skipped,
                results=a.results,
                missing_count=len(scan.missing),
            )

        store.update_audit(audit_id, _upd)

    try:
        store.update_audit(
            audit_id,
            lambda a: (setattr(a, "state", "running"), setattr(a, "message", "Starting audit...")),
        )

        for idx, ctrl in enumerate(selected_controls, start=1):
            if is_cancelled and is_cancelled():
                raise asyncio.CancelledError
            plan = plans_by_id.get(ctrl.id) or build_fallback_plan(ctrl)
            store.update_audit(
                audit_id,
                lambda a, i=idx, name=ctrl.name: setattr(
                    a, "message", f"Testing {i} of {total}: {name}"
                ),
            )
            res = await _evaluate_single_control(
                audit_id=audit_id,
                scan=scan,
                ctrl=ctrl,
                plan=plan,
                controls_by_id=controls_by_id,
                store=store,
                browser=browser,
                gemma=gemma,
                set_waiting=set_waiting,
            )
            if is_cancelled and is_cancelled():
                raise asyncio.CancelledError
            append_result(res, idx)

        def _finish(a: Audit) -> None:
            a.state = "done"
            a.waiting_for_gemma = False
            a.totals = compute_totals(
                found=len(scan.controls),
                tested=len(a.results),
                skipped=skipped,
                results=a.results,
                missing_count=len(scan.missing),
            )
            a.message = f"{a.totals.works} of {a.totals.tested} tested controls passed."

        store.update_audit(audit_id, _finish)
    except asyncio.CancelledError:
        def _mark_cancelled(a: Audit) -> None:
            a.state = "done"
            a.waiting_for_gemma = False
            tested_count = len(a.results)
            a.done = tested_count
            a.totals = compute_totals(
                found=len(scan.controls),
                tested=tested_count,
                skipped=max(0, len(scan.controls) - tested_count),
                results=a.results,
                missing_count=len(scan.missing),
            )
            a.message = f"Cancelled after {tested_count} of {total} controls ({a.totals.works} of {a.totals.tested} tested controls passed)."

        store.update_audit(audit_id, _mark_cancelled)
        raise
    except asyncio.TimeoutError:
        store.update_audit(
            audit_id,
            lambda a: (
                setattr(a, "state", "failed"),
                setattr(a, "waiting_for_gemma", False),
                setattr(a, "error", "Audit exceeded the 8-minute timeout."),
                setattr(a, "message", "Audit timed out after 8 minutes."),
            ),
        )
    except Exception as exc:
        logger.exception("Audit %s failed unexpectedly", audit_id)
        store.update_audit(
            audit_id,
            lambda a: (
                setattr(a, "state", "failed"),
                setattr(a, "waiting_for_gemma", False),
                setattr(a, "error", f"Audit failed: {type(exc).__name__}"),
                setattr(a, "message", "Audit stopped unexpectedly. Please try again."),
            ),
        )
    finally:
        store.release_audit_slot(audit_id)


def create_app(
    settings: Settings | None = None,
    *,
    browser_manager: BrowserManager | None = None,
    gemma_client: GemmaClient | None = None,
    store: MemoryStore | None = None,
) -> FastAPI:
    cfg = settings or load_settings()
    mem_store = store or MemoryStore(base_dir=cfg.temp_dir)
    browser = browser_manager or BrowserManager(allow_local=cfg.allow_local)
    gemma = gemma_client or GemmaClient(api_key=cfg.gemini_api_key, model=cfg.gemma_model)
    write_limiter = RateLimiter(
        max_requests=cfg.rate_limit_requests,
        window_seconds=cfg.rate_limit_window_seconds,
    )
    read_limiter = RateLimiter(
        max_requests=max(cfg.rate_limit_requests * 8, 240),
        window_seconds=cfg.rate_limit_window_seconds,
    )
    audit_tasks: dict[str, asyncio.Task] = {}
    cancelled_audits: set[str] = set()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if browser_manager is None:
            try:
                await browser.start()
            except Exception:
                logger.exception("Failed to launch Chromium on startup.")
        yield
        if browser_manager is None:
            await browser.stop()

    app = FastAPI(title="UIAutopsy API", version="0.1.0", lifespan=lifespan)

    allowed_origins = [o.strip().rstrip("/") for o in cfg.frontend_origin.split(",") if o.strip().rstrip("/")]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Access-Password", "X-Access-Code", "X-User-Gemma-Key"],
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException):
        if isinstance(exc.detail, tuple) and len(exc.detail) == 2:
            code, msg = exc.detail
            return _error_response(exc.status_code, str(code), str(msg))
        code_map = {
            400: "bad_input",
            401: "unauthorized",
            403: "forbidden",
            404: "not_found",
            413: "file_too_large",
            422: "invalid_data",
            429: "rate_limited",
            503: "service_unavailable",
        }
        return _error_response(
            exc.status_code,
            code_map.get(exc.status_code, "error"),
            str(exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {"msg": "Invalid request payload."}
        return _error_response(422, "invalid_data", str(first.get("msg", "Invalid data.")))

    def _resolve_auth(
        request: Request,
        x_access_password: str | None,
        x_access_code: str | None,
        x_user_gemma_key: str | None,
    ) -> AuthContext:
        client_ip = request.client.host if request.client else "unknown"
        user_key = (x_user_gemma_key or "").strip()
        if user_key:
            if len(user_key) < 10 or any(ch.isspace() for ch in user_key):
                raise HTTPException(
                    status_code=401,
                    detail=("invalid_key", "Your Gemma API key looks invalid. Check it and try again (never saved or logged)."),
                )
            owner_hash = compute_owner_hash(mem_store.owner_secret, "user_key", user_key)
            return AuthContext(mode="user_key", owner_hash=owner_hash, client_ip=client_ip, user_api_key=user_key)

        code = (x_access_code if x_access_code is not None else x_access_password)
        if code is not None and code.strip():
            clean_code = code.strip()
            if not cfg.access_password:
                raise HTTPException(
                    status_code=503,
                    detail=("server_misconfigured", "Access code is not configured on this server. Use your own Gemma API key instead."),
                )
            if not check_access_password(clean_code, cfg.access_password):
                raise HTTPException(
                    status_code=401,
                    detail=("wrong_code", "Wrong access code. Check your code or use your own Gemma API key."),
                )
            owner_hash = compute_owner_hash(mem_store.owner_secret, "code", clean_code)
            return AuthContext(mode="code", owner_hash=owner_hash, client_ip=client_ip)

        raise HTTPException(
            status_code=401,
            detail=("wrong_code", "Enter an access code or use your own Gemma API key to continue."),
        )

    def _gemma_for_auth(auth: AuthContext) -> GemmaClient:
        if auth.mode == "user_key":
            return GemmaClient(api_key=auth.user_api_key or "", model=cfg.gemma_model)
        return gemma

    def require_auth_and_rate_limit(
        request: Request,
        x_access_password: str | None = Header(default=None, alias="X-Access-Password"),
        x_access_code: str | None = Header(default=None, alias="X-Access-Code"),
        x_user_gemma_key: str | None = Header(default=None, alias="X-User-Gemma-Key"),
    ) -> AuthContext:
        client_ip = request.client.host if request.client else "unknown"
        if not write_limiter.allow(client_ip):
            raise HTTPException(
                status_code=429,
                detail=("rate_limited", "Too many requests. Please wait a minute and try again."),
            )
        return _resolve_auth(request, x_access_password, x_access_code, x_user_gemma_key)

    def require_read_auth_and_rate_limit(
        request: Request,
        x_access_password: str | None = Header(default=None, alias="X-Access-Password"),
        x_access_code: str | None = Header(default=None, alias="X-Access-Code"),
        x_user_gemma_key: str | None = Header(default=None, alias="X-User-Gemma-Key"),
    ) -> AuthContext:
        client_ip = request.client.host if request.client else "unknown"
        if not read_limiter.allow(client_ip):
            raise HTTPException(
                status_code=429,
                detail=("rate_limited", "Too many requests. Please wait a minute and try again."),
            )
        return _resolve_auth(request, x_access_password, x_access_code, x_user_gemma_key)

    def _raise_gemma_http(exc: Exception) -> None:
        if isinstance(exc, GemmaInvalidKeyError):
            raise HTTPException(
                status_code=401,
                detail=("invalid_key", "Your Gemma API key was rejected by Google. Check the key and try again (never saved or logged)."),
            )
        if isinstance(exc, GemmaQuotaError):
            raise HTTPException(
                status_code=429,
                detail=("quota_finished", "Gemma 4 API quota is finished for now. Try again later or use your own Gemma API key."),
            )
        raise HTTPException(
            status_code=503,
            detail=("model_unavailable", "Gemma 4 is temporarily overloaded or timed out on Google's side. Please try again in a moment."),
        )

    @app.get("/health")
    async def health(probe: bool = False):
        screenshot_ok = None
        if probe:
            try:
                size = await browser.take_health_screenshot()
                screenshot_ok = size > 0
            except Exception:
                screenshot_ok = False
        return {
            "status": "ok",
            "browser_ready": browser.is_ready(),
            "screenshot_ok": screenshot_ok,
            "gemma_model": cfg.gemma_model,
            "gemma_configured": gemma.configured,
            "code_enabled": bool(cfg.access_password),
            "allow_local": cfg.allow_local,
            "busy": mem_store.get_active_audit_id() is not None,
        }

    async def _read_design_images(
        single_image: UploadFile | None,
        multi_images: list[UploadFile],
    ) -> list[bytes]:
        uploads: list[UploadFile] = []
        if multi_images:
            uploads.extend(multi_images)
        if single_image is not None and single_image.filename:
            uploads.append(single_image)
        if not uploads:
            raise HTTPException(
                status_code=400,
                detail=("bad_input", "Upload at least one PNG or JPEG design image."),
            )
        if len(uploads) > MAX_DESIGN_IMAGES:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", f"Upload at most {MAX_DESIGN_IMAGES} design section images."),
            )
        out: list[bytes] = []
        total_bytes = 0
        for up in uploads:
            data = await up.read(MAX_IMAGE_BYTES + 1)
            _validate_image_upload(data)
            total_bytes += len(data)
            if total_bytes > MAX_TOTAL_DESIGN_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=("file_too_large", "Combined design images must be 15 MB or smaller."),
                )
            out.append(data)
        return out

    async def _perform_scan(
        *,
        scan_id: str,
        safe_url: str,
        img_bytes_list: list[bytes],
        clean_req: str,
        owner_hash: str,
        active_gemma: GemmaClient,
        section: str = "full",
        batch_offset: int = 0,
        on_progress=None,
        on_wait=None,
    ) -> ScanResponse:
        clean_section = section if section in {"full", "top", "middle", "bottom"} else "full"
        safe_offset = max(0, int(batch_offset))
        page_data = await browser.scan_page(
            safe_url,
            on_progress=on_progress,
            section=clean_section,
            batch_offset=safe_offset,
        )

        raw_slices = page_data.slices or []
        gemma_slices: list[tuple[str, bytes]] = (
            [(sl.label, sl.image_bytes) for sl in raw_slices]
            if raw_slices
            else [("Top", page_data.screenshot_bytes)]
        )

        plans: list[Plan] = []
        missing: list[str] = []
        gemma_ok = active_gemma.configured
        warning = page_data.warning

        # Verify screenshot matches the target URL BEFORE saving overlay screenshots or returning controls.
        if page_data.controls:
            if active_gemma.configured:
                if on_progress:
                    await on_progress(
                        72,
                        f"Checking design match & analysing {len(page_data.controls)} controls with Gemma 4...",
                    )
                try:
                    plans, missing = await active_gemma.understand(
                        design_images_bytes=img_bytes_list,
                        page_screenshots=gemma_slices,
                        controls=page_data.controls,
                        requirements=clean_req,
                        on_wait=on_wait,
                    )
                except (GemmaInvalidKeyError, DesignMismatchError):
                    mem_store.delete_run_files(scan_id)
                    raise
                except GemmaQuotaError:
                    gemma_ok = False
                    plans = [build_fallback_plan(c) for c in page_data.controls]
                    warning = warning or "Gemma 4 API quota finished; design-to-URL match could not be verified. Showing code-detected controls."
                except GemmaUnavailableError:
                    gemma_ok = False
                    plans = [build_fallback_plan(c) for c in page_data.controls]
                    warning = (
                        warning
                        or "Could not verify whether the uploaded screenshot matches this URL (both Gemma 4 models returned 503/504). Double-check that your URL and design image belong to the same page."
                    )
            else:
                gemma_ok = False
                plans = [build_fallback_plan(c) for c in page_data.controls]
                warning = warning or "Gemma 4 API key is not configured; design-to-URL match could not be verified."

        if on_progress:
            await on_progress(86, "Drawing numbered control overlays...")

        # Draw overlays on every captured viewport slice shifted by that slice's scroll Y offset.
        saved_slices: list[PageSlice] = []
        if raw_slices:
            for sl in raw_slices:
                shifted_items = [
                    (c.id, c.box.model_copy(update={"y": c.box.y - sl.y_offset}))
                    for c in page_data.controls
                ]
                overlay_png = draw_numbered_overlays(sl.image_bytes, shifted_items)
                fname = mem_store.save_image(scan_id, overlay_png, "png")
                saved_slices.append(PageSlice(label=sl.label, y_offset=sl.y_offset, image=fname))
            screenshot_name = saved_slices[0].image
        else:
            overlay_png = draw_numbered_overlays(
                page_data.screenshot_bytes,
                [(c.id, c.box) for c in page_data.controls],
            )
            screenshot_name = mem_store.save_image(scan_id, overlay_png, "png")
            saved_slices.append(PageSlice(label="Top", y_offset=0, image=screenshot_name))

        if on_progress:
            await on_progress(94, "Building control cards...")

        record = ScanRecord(
            scan_id=scan_id,
            url=page_data.url,
            page_title=page_data.page_title,
            screenshot_bytes=page_data.screenshot_bytes,
            screenshot_image=screenshot_name,
            design_image_bytes=img_bytes_list[0],
            design_images_bytes=img_bytes_list,
            slice_images=[s.model_dump() for s in saved_slices],
            section=clean_section,
            batch_offset=page_data.batch_offset,
            requirements=clean_req,
            viewport_width=page_data.viewport_width,
            viewport_height=page_data.viewport_height,
            controls=page_data.controls,
            omitted_controls=page_data.omitted_controls,
            plans=plans,
            missing=missing,
            gemma_available=gemma_ok,
            warning=warning,
            controls_note=page_data.controls_note,
            owner_hash=owner_hash,
        )
        mem_store.save_scan(record)

        return ScanResponse(
            scan_id=scan_id,
            url=page_data.url,
            page_title=page_data.page_title,
            screenshot_image=screenshot_name,
            slice_images=saved_slices,
            viewport_width=page_data.viewport_width,
            viewport_height=page_data.viewport_height,
            page_height=page_data.page_height,
            section=clean_section,  # type: ignore[arg-type]
            batch_offset=page_data.batch_offset,
            total_available_controls=page_data.total_available_controls or (len(page_data.controls) + page_data.omitted_controls),
            has_more_controls=page_data.has_more_controls,
            controls=page_data.controls,
            omitted_controls=page_data.omitted_controls,
            plans=plans,
            missing=missing,
            gemma_available=gemma_ok,
            warning=warning,
            controls_note=page_data.controls_note,
        )

    @app.post("/scan", response_model=ScanResponse)
    async def scan_endpoint(
        url: str = Form(...),
        image: UploadFile | None = File(default=None),
        images: list[UploadFile] = File(default_factory=list),
        requirements: str = Form(default=""),
        section: str = Form(default="full"),
        batch_offset: int = Form(default=0),
        auth: AuthContext = Depends(require_auth_and_rate_limit),
    ):
        clean_req = (requirements or "").strip()
        if len(clean_req) > MAX_REQUIREMENTS_CHARS:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", f"Requirements must be at most {MAX_REQUIREMENTS_CHARS} characters."),
            )
        clean_section = (section or "full").strip().lower()
        if clean_section not in {"full", "top", "middle", "bottom"}:
            raise HTTPException(status_code=422, detail=("invalid_data", "Invalid page section."))
        safe_offset = max(0, int(batch_offset))

        try:
            safe_url = validate_url(url, allow_local=cfg.allow_local)
        except URLBlockedError as exc:
            raise HTTPException(status_code=400, detail=("bad_url", str(exc)))

        img_bytes_list = await _read_design_images(image, images)

        scan_id = mem_store.new_id()
        try:
            return await _perform_scan(
                scan_id=scan_id,
                safe_url=safe_url,
                img_bytes_list=img_bytes_list,
                clean_req=clean_req,
                owner_hash=auth.owner_hash,
                active_gemma=_gemma_for_auth(auth),
                section=clean_section,
                batch_offset=safe_offset,
            )
        except GemmaInvalidKeyError as exc:
            _raise_gemma_http(exc)
        except DesignMismatchError as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "design_mismatch",
                    f"The uploaded design screenshot does not match this URL ({exc}). Please upload the matching screenshot or check the URL.",
                ),
            )
        except URLBlockedError as exc:
            raise HTTPException(status_code=400, detail=("bad_url", str(exc)))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=("bad_input", str(exc)))
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=("unreachable", f"Could not load target page: {str(exc)[:180]}"),
            )

    @app.post("/scans", response_model=ScanJobStatus)
    async def create_scan_job(
        url: str = Form(...),
        image: UploadFile | None = File(default=None),
        images: list[UploadFile] = File(default_factory=list),
        requirements: str = Form(default=""),
        section: str = Form(default="full"),
        batch_offset: int = Form(default=0),
        auth: AuthContext = Depends(require_auth_and_rate_limit),
    ):
        clean_req = (requirements or "").strip()
        if len(clean_req) > MAX_REQUIREMENTS_CHARS:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", f"Requirements must be at most {MAX_REQUIREMENTS_CHARS} characters."),
            )
        clean_section = (section or "full").strip().lower()
        if clean_section not in {"full", "top", "middle", "bottom"}:
            raise HTTPException(status_code=422, detail=("invalid_data", "Invalid page section."))
        safe_offset = max(0, int(batch_offset))
        try:
            safe_url = validate_url(url, allow_local=cfg.allow_local)
        except URLBlockedError as exc:
            raise HTTPException(status_code=400, detail=("bad_url", str(exc)))

        img_bytes_list = await _read_design_images(image, images)

        active_gemma = _gemma_for_auth(auth)
        owner_hash = auth.owner_hash
        scan_id = mem_store.new_id()
        initial = ScanJobStatus(
            scan_id=scan_id,
            state="running",
            progress=10,
            stage=f"Validated URL and {len(img_bytes_list)} design image(s) — starting browser...",
        )
        mem_store.save_scan_job(initial, owner_hash=owner_hash)

        async def on_progress(pct: int, stage: str) -> None:
            mem_store.update_scan_job(
                scan_id,
                lambda st: (
                    setattr(st, "progress", max(st.progress, min(99, pct))),
                    setattr(st, "stage", stage),
                ),
            )

        async def on_wait(waiting: bool) -> None:
            mem_store.update_scan_job(
                scan_id,
                lambda st: (
                    setattr(st, "waiting_for_gemma", waiting),
                    setattr(st, "stage", "Waiting for Gemma 4 (retrying)..." if waiting else st.stage),
                ),
            )

        async def _job() -> None:
            try:
                result = await _perform_scan(
                    scan_id=scan_id,
                    safe_url=safe_url,
                    img_bytes_list=img_bytes_list,
                    clean_req=clean_req,
                    owner_hash=owner_hash,
                    active_gemma=active_gemma,
                    section=clean_section,
                    batch_offset=safe_offset,
                    on_progress=on_progress,
                    on_wait=on_wait,
                )
                mem_store.update_scan_job(
                    scan_id,
                    lambda st: (
                        setattr(st, "state", "done"),
                        setattr(st, "progress", 100),
                        setattr(st, "stage", f"Scan complete — {len(result.controls)} controls ready."),
                        setattr(st, "waiting_for_gemma", False),
                        setattr(st, "result", result),
                    ),
                )
            except GemmaInvalidKeyError:
                mem_store.update_scan_job(
                    scan_id,
                    lambda st: (
                        setattr(st, "state", "failed"),
                        setattr(st, "waiting_for_gemma", False),
                        setattr(st, "error", "Your Gemma API key was rejected by Google. No fallback key was used."),
                        setattr(st, "stage", "Invalid Gemma API key."),
                    ),
                )
            except DesignMismatchError as exc:
                mem_store.update_scan_job(
                    scan_id,
                    lambda st: (
                        setattr(st, "state", "failed"),
                        setattr(st, "waiting_for_gemma", False),
                        setattr(
                            st,
                            "error",
                            f"The uploaded design screenshot does not match this URL ({exc}). Please upload the matching screenshot or check the URL.",
                        ),
                        setattr(st, "stage", "Screenshot does not match URL."),
                    ),
                )
            except (URLBlockedError, ValueError) as exc:
                mem_store.update_scan_job(
                    scan_id,
                    lambda st: (
                        setattr(st, "state", "failed"),
                        setattr(st, "waiting_for_gemma", False),
                        setattr(st, "error", str(exc)),
                        setattr(st, "stage", "Scan stopped."),
                    ),
                )
            except Exception as exc:
                mem_store.update_scan_job(
                    scan_id,
                    lambda st: (
                        setattr(st, "state", "failed"),
                        setattr(st, "waiting_for_gemma", False),
                        setattr(st, "error", f"Could not load target page: {str(exc)[:180]}"),
                        setattr(st, "stage", "Scan failed."),
                    ),
                )

        asyncio.create_task(_job())
        return initial

    @app.get("/scans/{scan_id}", response_model=ScanJobStatus)
    async def get_scan_job(
        scan_id: str,
        auth: AuthContext = Depends(require_read_auth_and_rate_limit),
    ):
        found = mem_store.get_scan_job_with_owner(scan_id)
        if found is None:
            raise HTTPException(
                status_code=404,
                detail=("not_found", "Scan job not found or expired."),
            )
        status, owner_hash = found
        if not check_owner_hash(auth.owner_hash, owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This scan belongs to a different access code or API key. Start a new audit to use your current key."),
            )
        return status

    @app.post("/audits", response_model=AuditCreateResponse)
    async def create_audit(
        payload: AuditCreateRequest,
        auth: AuthContext = Depends(require_auth_and_rate_limit),
    ):
        scan = mem_store.get_scan(payload.scan_id)
        if scan is None:
            raise HTTPException(
                status_code=400,
                detail=("scan_not_found", "Scan expired or not found. Please scan again."),
            )
        if not check_owner_hash(auth.owner_hash, scan.owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This scan belongs to a different access code or API key. Start a new audit to use your current key."),
            )
        valid_ids = {c.id for c in scan.controls}
        selected = [cid for cid in payload.control_ids if cid in valid_ids]
        if payload.control_ids and len(selected) != len(payload.control_ids):
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", "One or more selected control IDs do not belong to this scan."),
            )
        if not selected:
            raise HTTPException(
                status_code=400,
                detail=("bad_input", "Select at least one control to test."),
            )

        for ctrl_id, steps in payload.setup_steps_overrides.items():
            if ctrl_id not in valid_ids:
                raise HTTPException(
                    status_code=422,
                    detail=("invalid_data", f"Setup override targets unknown control ID {ctrl_id}."),
                )
            for step in steps:
                if step.control_id not in valid_ids:
                    raise HTTPException(
                        status_code=422,
                        detail=("invalid_data", f"Setup step references unknown control ID {step.control_id}."),
                    )

        audit_id = mem_store.new_id()
        if not mem_store.try_acquire_audit_slot(audit_id):
            raise HTTPException(
                status_code=503,
                detail=("busy", "Server is busy running another audit (1 audit at a time). Please wait or view the sample report."),
            )

        merged_plans: list[Plan] = []
        plans_by_id = {p.control_id: p for p in scan.plans}
        for ctrl in scan.controls:
            base = plans_by_id.get(ctrl.id) or build_fallback_plan(ctrl)
            updates: dict = {}
            override_expected = payload.expected_overrides.get(ctrl.id)
            override_purpose = payload.purpose_overrides.get(ctrl.id)
            if override_expected:
                updates["expected_change"] = override_expected
            if override_purpose:
                updates["purpose"] = override_purpose
            if ctrl.id in payload.setup_steps_overrides:
                updates["setup_steps"] = list(payload.setup_steps_overrides[ctrl.id])
            if updates:
                merged_plans.append(base.model_copy(update=updates))
            else:
                merged_plans.append(base.model_copy(deep=True))

        audit = Audit(
            id=audit_id,
            url=scan.url,
            state="queued",
            done=0,
            total=len(selected),
            message="Queued audit...",
            results=[],
            totals=compute_totals(
                found=len(scan.controls),
                tested=0,
                skipped=max(0, len(scan.controls) - len(selected)),
                results=[],
                missing_count=len(scan.missing),
            ),
            missing=list(scan.missing),
            controls=list(scan.controls),
            plans=merged_plans,
        )
        mem_store.save_audit(AuditRecord(audit=audit, scan_id=scan.scan_id, owner_hash=auth.owner_hash))

        active_gemma = _gemma_for_auth(auth)

        async def _guarded() -> None:
            await asyncio.wait_for(
                _run_audit_task(
                    audit_id=audit_id,
                    scan=scan,
                    selected_ids=selected,
                    plans_override=merged_plans,
                    store=mem_store,
                    browser=browser,
                    gemma=active_gemma,
                    is_cancelled=lambda: audit_id in cancelled_audits,
                ),
                timeout=AUDIT_TIMEOUT_SECONDS,
            )

        task = asyncio.create_task(_guarded())
        audit_tasks[audit_id] = task

        def _done_cb(t: asyncio.Task) -> None:
            audit_tasks.pop(audit_id, None)
            cancelled_audits.discard(audit_id)
            mem_store.release_audit_slot(audit_id)
            if t.cancelled():
                return
            exc = t.exception()
            if isinstance(exc, asyncio.TimeoutError):
                mem_store.update_audit(
                    audit_id,
                    lambda a: (
                        setattr(a, "state", "failed"),
                        setattr(a, "error", "Audit timed out after 8 minutes."),
                        setattr(a, "message", "Audit timed out after 8 minutes."),
                    ),
                )

        task.add_done_callback(_done_cb)
        return AuditCreateResponse(audit_id=audit_id)

    @app.post("/audits/{audit_id}/cancel", response_model=Audit)
    async def cancel_audit(
        audit_id: str,
        auth: AuthContext = Depends(require_auth_and_rate_limit),
    ):
        rec = mem_store.get_audit_record(audit_id)
        if rec is None:
            raise HTTPException(
                status_code=404,
                detail=("not_found", "Audit not found or expired."),
            )
        if not check_owner_hash(auth.owner_hash, rec.owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This audit belongs to a different access code or API key. Start a new audit to use your current key."),
            )
        if rec.audit.state in {"done", "failed"}:
            return rec.audit

        cancelled_audits.add(audit_id)
        task = audit_tasks.get(audit_id)
        if task is not None and not task.done():
            task.cancel()
            try:
                await asyncio.wait_for(task, timeout=2.5)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                pass

        def _ensure_cancelled(a: Audit) -> None:
            if a.state in {"done", "failed"}:
                return
            a.state = "done"
            a.waiting_for_gemma = False
            tested_count = len(a.results)
            a.done = tested_count
            a.totals = compute_totals(
                found=len(a.controls),
                tested=tested_count,
                skipped=max(0, len(a.controls) - tested_count),
                results=a.results,
                missing_count=len(a.missing),
            )
            a.message = f"Cancelled after {tested_count} of {a.total} controls ({a.totals.works} of {a.totals.tested} tested controls passed)."

        updated = mem_store.update_audit(audit_id, _ensure_cancelled)
        assert updated is not None
        return updated

    @app.get("/audits/{audit_id}", response_model=Audit)
    async def get_audit(
        audit_id: str,
        auth: AuthContext = Depends(require_read_auth_and_rate_limit),
    ):
        rec = mem_store.get_audit_record(audit_id)
        if rec is None:
            raise HTTPException(
                status_code=404,
                detail=("not_found", "Audit not found or expired. If the server restarted, please run it again."),
            )
        if not check_owner_hash(auth.owner_hash, rec.owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This audit belongs to a different access code or API key. Start a new audit to use your current key."),
            )
        return rec.audit

    @app.post("/audits/{audit_id}/retest", response_model=Audit)
    async def retest_control(
        audit_id: str,
        payload: ControlRetestRequest,
        auth: AuthContext = Depends(require_auth_and_rate_limit),
    ):
        rec = mem_store.get_audit_record(audit_id)
        if rec is None:
            raise HTTPException(
                status_code=404,
                detail=("not_found", "Audit not found or expired. Please run a new audit."),
            )
        if not check_owner_hash(auth.owner_hash, rec.owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This audit belongs to a different access code or API key. Start a new audit to use your current key."),
            )
        scan = mem_store.get_scan(rec.scan_id)
        if scan is None:
            raise HTTPException(
                status_code=404,
                detail=("scan_not_found", "Original scan expired. Please scan the page again."),
            )
        controls_by_id = {c.id for c in scan.controls}
        if payload.control_id not in controls_by_id:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", "Control ID does not belong to this audit."),
            )
        if payload.setup_steps is not None:
            for step in payload.setup_steps:
                if step.control_id not in controls_by_id:
                    raise HTTPException(
                        status_code=422,
                        detail=("invalid_data", f"Setup step references unknown control ID {step.control_id}."),
                    )

        slot_id = f"retest-{audit_id}-{payload.control_id}"
        if not mem_store.try_acquire_audit_slot(slot_id):
            raise HTTPException(
                status_code=503,
                detail=("busy", "Server is busy running another audit (1 audit at a time). Please wait or view the sample report."),
            )

        try:
            ctrl_map = {c.id: c for c in scan.controls}
            ctrl = ctrl_map[payload.control_id]
            existing_plan = next(
                (p for p in rec.audit.plans if p.control_id == payload.control_id),
                None,
            ) or next(
                (p for p in scan.plans if p.control_id == payload.control_id),
                build_fallback_plan(ctrl),
            )
            updates: dict = {}
            if payload.purpose is not None:
                updates["purpose"] = payload.purpose
            if payload.expected_change is not None:
                updates["expected_change"] = payload.expected_change
            if payload.setup_steps is not None:
                updates["setup_steps"] = list(payload.setup_steps)
            updated_plan = existing_plan.model_copy(update=updates) if updates else existing_plan.model_copy(deep=True)

            new_res = await asyncio.wait_for(
                _evaluate_single_control(
                    audit_id=audit_id,
                    scan=scan,
                    ctrl=ctrl,
                    plan=updated_plan,
                    controls_by_id=ctrl_map,
                    store=mem_store,
                    browser=browser,
                    gemma=_gemma_for_auth(auth),
                ),
                timeout=90,
            )

            def _apply(a: Audit) -> None:
                replaced_plan = False
                for i, p in enumerate(a.plans):
                    if p.control_id == payload.control_id:
                        a.plans[i] = updated_plan
                        replaced_plan = True
                        break
                if not replaced_plan:
                    a.plans.append(updated_plan)

                replaced_res = False
                for i, r in enumerate(a.results):
                    if r.control_id == payload.control_id:
                        a.results[i] = new_res
                        replaced_res = True
                        break
                if not replaced_res:
                    a.results.append(new_res)

                a.results.sort(key=lambda r: r.control_id)
                a.done = len(a.results)
                a.total = max(a.total, len(a.results))
                skipped = max(0, len(scan.controls) - len(a.results))
                a.totals = compute_totals(
                    found=len(scan.controls),
                    tested=len(a.results),
                    skipped=skipped,
                    results=a.results,
                    missing_count=len(scan.missing),
                )
                a.message = f"{a.totals.works} of {a.totals.tested} tested controls passed."

            updated_audit = mem_store.update_audit(audit_id, _apply)
            assert updated_audit is not None
            return updated_audit
        except asyncio.TimeoutError:
            raise HTTPException(
                status_code=503,
                detail=("timeout", "Re-audit timed out after 90 seconds. Please try again."),
            )
        finally:
            mem_store.release_audit_slot(slot_id)

    @app.get("/audits/{run_id}/images/{name}")
    async def get_image(
        run_id: str,
        name: str,
        auth: AuthContext = Depends(require_read_auth_and_rate_limit),
    ):
        owner_hash = mem_store.get_run_owner_hash(run_id)
        if owner_hash is not None and not check_owner_hash(auth.owner_hash, owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This screenshot belongs to a different access code or API key."),
            )
        path = mem_store.get_image_path(run_id, name)
        if path is None:
            raise HTTPException(
                status_code=404,
                detail=("not_found", "Screenshot not found or expired."),
            )
        media = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
        return FileResponse(path, media_type=media, headers={"Cache-Control": "private, max-age=3600"})

    @app.post("/fixes", response_model=FixResponse)
    async def suggest_fixes(
        mode: str = Form(default="single"),
        audit_id: str = Form(default=""),
        control_ids: str = Form(default="[]"),
        note: str = Form(default=""),
        images: list[UploadFile] = File(default_factory=list),
        code_files: list[UploadFile] = File(default_factory=list),
        auth: AuthContext = Depends(require_auth_and_rate_limit),
    ):
        clean_mode = (mode or "single").strip().lower()
        if clean_mode not in {"single", "all_broken", "general"}:
            raise HTTPException(status_code=422, detail=("invalid_data", "Invalid fix mode."))

        clean_note = (note or "").strip()
        if len(clean_note) > MAX_REQUIREMENTS_CHARS:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", f"Note must be at most {MAX_REQUIREMENTS_CHARS} characters."),
            )

        try:
            parsed_ids_raw = json.loads(control_ids or "[]")
            if not isinstance(parsed_ids_raw, list) or not all(isinstance(x, int) for x in parsed_ids_raw):
                raise ValueError("control_ids must be a JSON array of integers.")
            requested_ids = list(dict.fromkeys(parsed_ids_raw))
        except Exception:
            raise HTTPException(status_code=422, detail=("invalid_data", "control_ids must be a JSON list of integers."))

        if len(images) > MAX_FIX_IMAGES:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", f"Attach at most {MAX_FIX_IMAGES} extra images."),
            )
        if len(code_files) > MAX_FIX_CODE_FILES:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", f"Attach at most {MAX_FIX_CODE_FILES} code files."),
            )

        model_images: list[tuple[str, bytes]] = []
        for idx_img, img_file in enumerate(images, start=1):
            raw_img = await img_file.read(MAX_IMAGE_BYTES + 1)
            if not raw_img:
                continue
            _validate_image_upload(raw_img)
            safe_name = Path(img_file.filename or f"attachment-{idx_img}.png").name[:60]
            model_images.append((f"user image: {safe_name}", raw_img))

        code_snippets: list[tuple[str, str]] = []
        for cf in code_files:
            raw_name = Path(cf.filename or "").name[:80]
            ext = Path(raw_name).suffix.lower()
            if ext not in ALLOWED_CODE_EXTENSIONS:
                raise HTTPException(
                    status_code=422,
                    detail=("invalid_data", f"File type '{ext or 'unknown'}' is not supported for code attachments."),
                )
            data = await cf.read(MAX_CODE_FILE_BYTES + 1)
            if len(data) > MAX_CODE_FILE_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=("file_too_large", f"Code file '{raw_name}' exceeds the 100 KB limit."),
                )
            code_snippets.append((raw_name, data.decode("utf-8", errors="replace")))

        issues: list[dict] = []
        valid_cids: set[int] | None = None
        target_url = ""
        audit_rec = mem_store.get_audit_record(audit_id.strip()) if audit_id.strip() else None
        if audit_rec is not None and not check_owner_hash(auth.owner_hash, audit_rec.owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This audit belongs to a different access code or API key. Start a new audit to use your current key."),
            )
        audit = audit_rec.audit if audit_rec is not None else None

        if audit is not None:
            target_url = audit.url
            by_id = {r.control_id: r for r in audit.results}
            plans_by_id = {p.control_id: p for p in audit.plans}
            if clean_mode == "all_broken":
                selected_results = [r for r in audit.results if r.status == "broken"]
            elif requested_ids:
                selected_results = [by_id[cid] for cid in requested_ids if cid in by_id]
            else:
                selected_results = [r for r in audit.results if r.status in {"broken", "unclear"}][:4]

            valid_cids = {r.control_id for r in audit.results}
            evidence_budget = max(0, 4 - len(model_images))
            controls_by_id = {c.id: c for c in audit.controls}
            for res in selected_results:
                plan = plans_by_id.get(res.control_id)
                ctrl = controls_by_id.get(res.control_id)
                issues.append(
                    {
                        "control_id": res.control_id,
                        "name": res.control_name or (ctrl.name if ctrl else f"Control #{res.control_id}"),
                        "role": res.control_role or (ctrl.role if ctrl else "control"),
                        "locator": ctrl.locator if ctrl else "",
                        "status": res.status,
                        "decided_by": res.decided_by,
                        "tries": res.tries,
                        "clicked_real_control": True,
                        "reason": res.reason,
                        "expected_change": res.expected_change or (plan.expected_change if plan else ""),
                        "actions_log": res.actions_log[:8],
                        "diffs": res.diffs[:8],
                        "errors": res.errors[:6],
                    }
                )
                for kind, img_name in (("before", res.before_image), ("after", res.after_image)):
                    if evidence_budget <= 0 or not img_name:
                        continue
                    path = mem_store.get_image_path(audit.id, img_name)
                    if path is not None:
                        model_images.append((f"#{res.control_id} {res.control_name or ''} {kind}", path.read_bytes()))
                        evidence_budget -= 1
        elif audit_id.strip() and clean_mode != "general":
            raise HTTPException(
                status_code=404,
                detail=("not_found", "Audit not found or expired. Please run the audit again."),
            )

        if not issues and not clean_note and not code_snippets and not model_images:
            raise HTTPException(
                status_code=400,
                detail=("bad_input", "Select a control, run an audit, or enter a note describing what to fix or check."),
            )

        active_gemma = _gemma_for_auth(auth)
        if not active_gemma.configured:
            raise HTTPException(
                status_code=503,
                detail=("model_unavailable", "GEMINI_API_KEY is not configured on the backend."),
            )

        try:
            return await active_gemma.suggest_fix(
                mode=clean_mode,
                target_url=target_url,
                issues=issues,
                note=clean_note,
                images=model_images,
                code_snippets=code_snippets,
                valid_control_ids=valid_cids,
            )
        except GemmaUnavailableError as exc:
            _raise_gemma_http(exc)

    @app.post("/chat", response_model=ChatResponse)
    async def chat_endpoint(
        message: str = Form(...),
        history: str = Form(default="[]"),
        audit_id: str = Form(default=""),
        scan_id: str = Form(default=""),
        selected_control_id: str = Form(default=""),
        images: list[UploadFile] = File(default_factory=list),
        code_files: list[UploadFile] = File(default_factory=list),
        auth: AuthContext = Depends(require_auth_and_rate_limit),
    ):
        clean_msg = (message or "").strip()
        if not clean_msg:
            raise HTTPException(status_code=400, detail=("bad_input", "Type a question for Gemma 4."))
        if len(clean_msg) > MAX_REQUIREMENTS_CHARS:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", f"Message must be at most {MAX_REQUIREMENTS_CHARS} characters."),
            )

        try:
            raw_history = json.loads(history or "[]")
            if not isinstance(raw_history, list):
                raise ValueError("history must be a JSON array")
            parsed_history = []
            for item in raw_history:
                if not isinstance(item, dict):
                    raise ValueError("history items must be objects")
                if item.get("role") in {"user", "assistant"} and isinstance(item.get("text"), str):
                    parsed_history.append({"role": str(item["role"]), "text": str(item["text"])})
        except Exception:
            raise HTTPException(
                status_code=422,
                detail=("invalid_data", "history must be a JSON array of {role, text} messages."),
            )

        if len(images) > MAX_FIX_IMAGES:
            raise HTTPException(status_code=422, detail=("invalid_data", f"Attach at most {MAX_FIX_IMAGES} images."))
        if len(code_files) > MAX_FIX_CODE_FILES:
            raise HTTPException(status_code=422, detail=("invalid_data", f"Attach at most {MAX_FIX_CODE_FILES} code files."))

        model_images: list[tuple[str, bytes]] = []
        for idx_img, img_file in enumerate(images, start=1):
            raw_img = await img_file.read(MAX_IMAGE_BYTES + 1)
            if not raw_img:
                continue
            _validate_image_upload(raw_img)
            safe_name = Path(img_file.filename or f"attachment-{idx_img}.png").name[:60]
            model_images.append((f"user image: {safe_name}", raw_img))

        code_snippets: list[tuple[str, str]] = []
        for cf in code_files:
            raw_name = Path(cf.filename or "").name[:80]
            ext = Path(raw_name).suffix.lower()
            if ext not in ALLOWED_CODE_EXTENSIONS:
                raise HTTPException(
                    status_code=422,
                    detail=("invalid_data", f"File type '{ext or 'unknown'}' is not supported."),
                )
            data = await cf.read(MAX_CODE_FILE_BYTES + 1)
            if len(data) > MAX_CODE_FILE_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=("file_too_large", f"Code file '{raw_name}' exceeds the 100 KB limit."),
                )
            code_snippets.append((raw_name, data.decode("utf-8", errors="replace")))

        sel_id: int | None = None
        if selected_control_id.strip().isdigit():
            sel_id = int(selected_control_id.strip())

        context_summary: dict | None = None
        audit_rec = mem_store.get_audit_record(audit_id.strip()) if audit_id.strip() else None
        if audit_rec is not None and not check_owner_hash(auth.owner_hash, audit_rec.owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This audit belongs to a different access code or API key. Start a new audit to use your current key."),
            )
        audit = audit_rec.audit if audit_rec is not None else None
        scan = mem_store.get_scan(scan_id.strip()) if scan_id.strip() else None
        if scan is not None and not check_owner_hash(auth.owner_hash, scan.owner_hash):
            raise HTTPException(
                status_code=403,
                detail=("owner_mismatch", "This scan belongs to a different access code or API key. Start a new scan to use your current key."),
            )

        if audit is not None:
            context_summary = {
                "url": audit.url,
                "state": audit.state,
                "totals": audit.totals.model_dump(),
                "selected_control_id": sel_id,
                "results": [
                    {
                        "id": r.control_id,
                        "name": r.control_name,
                        "role": r.control_role,
                        "status": r.status,
                        "decided_by": r.decided_by,
                        "expected": r.expected_change,
                        "reason": r.reason,
                        "diffs": r.diffs[:5],
                        "errors": r.errors[:4],
                    }
                    for r in audit.results[:20]
                ],
                "missing_from_page": audit.missing[:10],
            }
            if sel_id is not None:
                match_res = next((r for r in audit.results if r.control_id == sel_id), None)
                if match_res:
                    for kind, img_name in (("before", match_res.before_image), ("after", match_res.after_image)):
                        if img_name and len(model_images) < 4:
                            path = mem_store.get_image_path(audit.id, img_name)
                            if path is not None:
                                model_images.append((f"#{sel_id} {kind}", path.read_bytes()))
        elif scan is not None:
            context_summary = {
                "url": scan.url,
                "page_title": scan.page_title,
                "selected_control_id": sel_id,
                "controls": [
                    {"id": c.id, "role": c.role, "name": c.name}
                    for c in scan.controls[:25]
                ],
                "plans": [
                    {"control_id": p.control_id, "expected_change": p.expected_change, "risky": p.risky}
                    for p in scan.plans[:25]
                ],
                "missing_from_page": scan.missing[:10],
            }
            if scan.screenshot_image and len(model_images) < 4:
                path = mem_store.get_image_path(scan.scan_id, scan.screenshot_image)
                if path is not None:
                    model_images.append(("page snapshot", path.read_bytes()))

        active_gemma = _gemma_for_auth(auth)
        if not active_gemma.configured:
            raise HTTPException(
                status_code=503,
                detail=("model_unavailable", "GEMINI_API_KEY is not configured on the backend."),
            )

        try:
            reply = await active_gemma.chat(
                message=clean_msg,
                history=parsed_history,
                context_summary=context_summary,
                images=model_images,
                code_snippets=code_snippets,
            )
            return ChatResponse(reply=reply, model=active_gemma.model, used_context=context_summary is not None)
        except GemmaUnavailableError as exc:
            _raise_gemma_http(exc)

    app.state.settings = cfg
    app.state.store = mem_store
    app.state.browser = browser
    app.state.gemma = gemma
    return app


app = create_app()
