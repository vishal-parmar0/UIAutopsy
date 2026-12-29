"""Isolated control-testing audit orchestration service (Phase 6 core; Phase 7 AI layer)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.browser.run import BrowserError, BrowserManager, ControlRunEvidence
from app.config import AUDIT_TIMEOUT_SECONDS, RETEST_TIMEOUT_SECONDS
from app.errors import ApiErrorException
from app.judge.rules import build_fallback_plan, classify_deterministic_evidence, expects_no_change
from app.judge.verdict import compute_audit_totals, format_audit_summary
from app.models import (
    AIAssessment,
    Audit,
    AuditResult,
    Control,
    DeterministicVerdict,
    Plan,
    SetupStep,
)
from app.store import MemoryStore

logger = logging.getLogger("uiautopsy.audit")

_ACTIONABLE_REPEAT_ROLES: frozenset[str] = frozenset(
    {"button", "checkbox", "radio", "switch", "combobox", "tab"}
)


def _merge_plan_with_overrides(
    control: Control,
    base_plan: Plan | None,
    *,
    purpose_override: str | None = None,
    expected_override: str | None = None,
    setup_steps_override: list[SetupStep] | None = None,
) -> Plan:
    plan = base_plan if base_plan is not None else build_fallback_plan(control)
    return Plan(
        control_id=control.id,
        purpose=purpose_override if purpose_override is not None else plan.purpose,
        expected_change=(
            expected_override if expected_override is not None else plan.expected_change
        ),
        setup_steps=(
            list(setup_steps_override)
            if setup_steps_override is not None
            else list(plan.setup_steps)
        ),
        risky=plan.risky,
    )


def _save_evidence_images(
    store: MemoryStore,
    audit_id: str,
    evidence: ControlRunEvidence,
) -> tuple[str | None, str | None]:
    before_name = store.save_run_file(audit_id, evidence.before_png, ext="png") if evidence.before_png else None
    after_name = store.save_run_file(audit_id, evidence.after_png, ext="png") if evidence.after_png else None
    return before_name, after_name


async def evaluate_single_control(
    *,
    audit_id: str,
    url: str,
    control: Control,
    plan: Plan,
    controls_by_id: dict[int, Control],
    browser: BrowserManager,
    store: MemoryStore,
) -> tuple[AuditResult, bytes | None, bytes | None]:
    """Run isolated test (with 2-try confirmation on zero-diff actionable controls) and classify."""
    try:
        evidence = await browser.test_control_once(
            url,
            control,
            controls_by_id=controls_by_id,
            setup_steps=plan.setup_steps,
        )
    except BrowserError as exc:
        det = DeterministicVerdict(
            status="unclear",
            reason=exc.message,
            evidence=[f"error_code={exc.code}"],
            confidence="low",
            limitations=["Browser could not complete the isolated test run."],
        )
        return (
            AuditResult(
                control_id=control.id,
                status=det.status,
                decided_by="code",
                reason=det.reason,
                deterministic_verdict=det,
                interaction_type="none",
                initial_url=url,
                final_url=url,
                duration_ms=0,
                tries=1,
                errors=[exc.message],
            ),
            None,
            None,
        )

    # Confirm silent no-op on actionable controls with a second fresh isolated context.
    if (
        control.role in _ACTIONABLE_REPEAT_ROLES
        and not evidence.diffs
        and not evidence.setup_diffs
        and not evidence.console_errors
        and not evidence.page_errors
        and not evidence.dialogs
        and not evidence.downloads
        and not evidence.new_tabs
        and not evidence.not_found
        and not evidence.unclear_reason
        and not evidence.blocked_request
        and not expects_no_change(plan.expected_change)
    ):
        try:
            second = await browser.test_control_once(
                url,
                control,
                controls_by_id=controls_by_id,
                setup_steps=plan.setup_steps,
            )
            second.tries = 2
            evidence = second
        except BrowserError:
            evidence.tries = 2
            evidence.limitations.append("Second confirmation run failed due to a browser error.")

    det_verdict = classify_deterministic_evidence(
        evidence.to_judge_dict(),
        expected_change=plan.expected_change,
    )
    before_name, after_name = _save_evidence_images(store, audit_id, evidence)
    all_errors = [*evidence.console_errors, *evidence.page_errors]
    if evidence.error:
        all_errors.append(evidence.error)

    result = AuditResult(
        control_id=control.id,
        status=det_verdict.status,
        decided_by="code",
        reason=det_verdict.reason,
        deterministic_verdict=det_verdict,
        ai_assessment=None,
        needs_review=False,
        interaction_type=evidence.interaction_type,
        initial_url=evidence.initial_url,
        final_url=evidence.final_url,
        duration_ms=evidence.duration_ms,
        before_image=before_name,
        after_image=after_name,
        tries=evidence.tries,
        diffs=evidence.diffs,
        setup_diffs=evidence.setup_diffs,
        actions=evidence.actions,
        errors=all_errors,
        blocked_request=evidence.blocked_request,
    )
    return result, evidence.before_png, evidence.after_png


async def _run_ai_assessment_for_result(
    *,
    result: AuditResult,
    control: Control,
    plan: Plan,
    before_png: bytes | None,
    after_png: bytes | None,
    gemma_client: Any,
    analyze_with_ai: bool,
) -> AuditResult:
    """Attach a separate Gemma 4 assessment without ever overwriting deterministic_verdict."""
    if not analyze_with_ai:
        return result.model_copy(
            update={
                "ai_assessment": AIAssessment(
                    status="skipped",
                    explanation="AI analysis was disabled for this audit run.",
                )
            }
        )

    if gemma_client is None:
        return result.model_copy(
            update={
                "ai_assessment": AIAssessment(
                    status="unavailable",
                    error_code="model_unavailable",
                    error_message=(
                        "Gemma 4 is not configured for this request. "
                        "Provide a Gemma API key or set GEMINI_API_KEY to enable AI explanations."
                    ),
                )
            }
        )

    try:
        assessment: AIAssessment = await gemma_client.analyze_control_evidence(
            control=control,
            plan=plan,
            result=result,
            before_png=before_png,
            after_png=after_png,
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("Gemma analysis failed for control #%d (%s)", control.id, type(exc).__name__)
        assessment = AIAssessment(
            status="error",
            error_code=getattr(exc, "code", "ai_error"),
            error_message=str(exc) or "Gemma 4 could not analyze this control's evidence.",
        )

    needs_review = result.needs_review
    if assessment.status == "completed" and assessment.agrees_with_deterministic is False:
        needs_review = True

    # CRITICAL INVARIANT: never overwrite result.status, result.decided_by, or result.deterministic_verdict.
    return result.model_copy(
        update={
            "ai_assessment": assessment,
            "needs_review": needs_review,
        }
    )


async def run_audit_task(
    *,
    audit_id: str,
    scan_id: str,
    owner_hash: str,
    selected_controls: list[Control],
    plans_by_id: dict[int, Plan],
    all_controls_by_id: dict[int, Control],
    url: str,
    found_count: int,
    missing_items: list[Any],
    store: MemoryStore,
    browser: BrowserManager,
    cancelled_audits: set[str],
    gemma_client: Any = None,
    analyze_with_ai: bool = True,
    timeout_seconds: float = AUDIT_TIMEOUT_SECONDS,
) -> None:
    """Background task executing Phase 6 control tests and Phase 7 AI assessments."""
    results: list[AuditResult] = []
    evidence_images: dict[int, tuple[bytes | None, bytes | None]] = {}
    ai_total = len(selected_controls) if (analyze_with_ai and gemma_client is not None) else 0
    ai_done = 0

    def _persist(
        *,
        state: str,
        message: str,
        ai_stage: str = "",
        error: str | None = None,
        waiting_for_gemma: bool = False,
    ) -> None:
        sorted_results = sorted(results, key=lambda item: item.control_id)
        totals = compute_audit_totals(found_count, sorted_results, missing_items)
        audit = Audit(
            id=audit_id,
            url=url,
            state=state,  # type: ignore[arg-type]
            done=len(sorted_results),
            total=len(selected_controls),
            ai_done=ai_done,
            ai_total=ai_total,
            ai_stage=ai_stage,
            message=message,
            results=sorted_results,
            totals=totals,
            missing=list(missing_items),
            controls=list(all_controls_by_id.values()),
            plans=[plans_by_id[c.id] for c in all_controls_by_id.values() if c.id in plans_by_id],
            error=error,
            waiting_for_gemma=waiting_for_gemma,
        )
        store.save_audit(audit, scan_id, owner_hash)

    cancelled = False
    try:
        async with asyncio.timeout(timeout_seconds):
            # Stage A (Phase 6): deterministic control testing with isolated contexts.
            for idx, ctrl in enumerate(selected_controls, start=1):
                if audit_id in cancelled_audits:
                    cancelled = True
                    break
                _persist(
                    state="running",
                    message=f"Testing control {idx} of {len(selected_controls)}: {ctrl.name}",
                    ai_stage="pending" if ai_total else "disabled",
                )
                plan = plans_by_id.get(ctrl.id, build_fallback_plan(ctrl))
                res, before_png, after_png = await evaluate_single_control(
                    audit_id=audit_id,
                    url=url,
                    control=ctrl,
                    plan=plan,
                    controls_by_id=all_controls_by_id,
                    browser=browser,
                    store=store,
                )
                results.append(res)
                evidence_images[ctrl.id] = (before_png, after_png)
                totals = compute_audit_totals(found_count, results, missing_items)
                _persist(
                    state="running",
                    message=f"Tested {totals.tested} of {len(selected_controls)} controls.",
                    ai_stage="pending" if ai_total else "disabled",
                )

            # Stage B (Phase 7): Gemma 4 analysis on completed deterministic evidence.
            # Runs even if deterministic tests were partially completed, unless cancelled.
            if not cancelled:
                if analyze_with_ai and gemma_client is not None:
                    updated_results: list[AuditResult] = []
                    for idx, res in enumerate(results, start=1):
                        if audit_id in cancelled_audits:
                            cancelled = True
                            updated_results.extend(results[idx - 1 :])
                            break
                        ctrl = all_controls_by_id[res.control_id]
                        plan = plans_by_id.get(ctrl.id, build_fallback_plan(ctrl))
                        before_png, after_png = evidence_images.get(ctrl.id, (None, None))
                        _persist(
                            state="running",
                            message=f"Analyzing evidence with Gemma 4 ({idx} of {len(results)}): {ctrl.name}",
                            ai_stage="running",
                            waiting_for_gemma=True,
                        )
                        enriched = await _run_ai_assessment_for_result(
                            result=res,
                            control=ctrl,
                            plan=plan,
                            before_png=before_png,
                            after_png=after_png,
                            gemma_client=gemma_client,
                            analyze_with_ai=True,
                        )
                        updated_results.append(enriched)
                        ai_done += 1
                    results = updated_results
                    evidence_images.clear()
                else:
                    status_val = "skipped" if not analyze_with_ai else "unavailable"
                    msg = (
                        "AI analysis was disabled for this audit run."
                        if status_val == "skipped"
                        else "Gemma 4 is not configured for this request. Deterministic verdicts remain fully available."
                    )
                    results = [
                        r.model_copy(
                            update={
                                "ai_assessment": AIAssessment(
                                    status=status_val,  # type: ignore[arg-type]
                                    explanation=msg if status_val == "skipped" else "",
                                    error_code="model_unavailable" if status_val == "unavailable" else None,
                                    error_message=msg if status_val == "unavailable" else None,
                                )
                            }
                        )
                        for r in results
                    ]

        totals = compute_audit_totals(found_count, results, missing_items)
        summary = format_audit_summary(
            totals,
            cancelled=cancelled,
            total_selected=len(selected_controls),
        )
        _persist(
            state="done",
            message=summary,
            ai_stage=(
                "cancelled"
                if cancelled
                else ("completed" if ai_total else ("skipped" if not analyze_with_ai else "unavailable"))
            ),
            waiting_for_gemma=False,
        )
    except asyncio.CancelledError:
        totals = compute_audit_totals(found_count, results, missing_items)
        summary = format_audit_summary(
            totals,
            cancelled=True,
            total_selected=len(selected_controls),
        )
        _persist(
            state="done",
            message=summary,
            ai_stage="cancelled",
            waiting_for_gemma=False,
        )
        raise
    except TimeoutError:
        totals = compute_audit_totals(found_count, results, missing_items)
        _persist(
            state="done",
            message=(
                f"Audit reached its time limit after {totals.tested} of {len(selected_controls)} controls "
                f"({totals.works} of {totals.tested} tested controls passed)."
            ),
            ai_stage="timeout",
            error="Audit exceeded the maximum execution time limit; partial results were kept.",
            waiting_for_gemma=False,
        )
    except Exception as exc:
        logger.error("Unexpected background audit error (%s)", type(exc).__name__)
        totals = compute_audit_totals(found_count, results, missing_items)
        _persist(
            state="failed",
            message=f"Audit stopped after {totals.tested} controls.",
            ai_stage="error",
            error="An unexpected error occurred during audit execution.",
            waiting_for_gemma=False,
        )
    finally:
        evidence_images.clear()
        cancelled_audits.discard(audit_id)
        store.release_slot(audit_id)


async def retest_single_control(
    *,
    audit_id: str,
    control_id: int,
    purpose: str | None,
    expected_change: str | None,
    setup_steps: list[SetupStep] | None,
    analyze_with_ai: bool,
    store: MemoryStore,
    browser: BrowserManager,
    gemma_client: Any = None,
    timeout_seconds: float = RETEST_TIMEOUT_SECONDS,
) -> Audit:
    """Re-run one control with optional plan overrides and update the stored Audit."""
    record = store.get_audit_record(audit_id)
    if record is None:
        raise ApiErrorException(404, "not_found", "Audit not found or expired.")

    scan_record = store.get_scan_record(record.scan_id)
    if scan_record is None:
        raise ApiErrorException(404, "scan_not_found", "Associated scan not found or expired.")

    controls_by_id = {c.id: c for c in scan_record.scan.controls}
    control = controls_by_id.get(control_id)
    if control is None:
        raise ApiErrorException(422, "invalid_data", f"Unknown control_id: {control_id}.")

    if setup_steps:
        for step in setup_steps:
            if step.control_id not in controls_by_id:
                raise ApiErrorException(
                    422,
                    "invalid_data",
                    f"Unknown setup step control_id: {step.control_id}.",
                )

    slot_id = f"retest-{audit_id}"
    if not store.try_acquire_slot(slot_id):
        raise ApiErrorException(
            503,
            "busy",
            "Another scan, audit, or retest is currently running. Please wait and try again.",
        )

    try:
        base_plan = next((p for p in record.audit.plans if p.control_id == control_id), None)
        merged_plan = _merge_plan_with_overrides(
            control,
            base_plan,
            purpose_override=purpose,
            expected_override=expected_change,
            setup_steps_override=setup_steps,
        )

        async with asyncio.timeout(timeout_seconds):
            new_result, before_png, after_png = await evaluate_single_control(
                audit_id=audit_id,
                url=record.audit.url,
                control=control,
                plan=merged_plan,
                controls_by_id=controls_by_id,
                browser=browser,
                store=store,
            )
            new_result = await _run_ai_assessment_for_result(
                result=new_result,
                control=control,
                plan=merged_plan,
                before_png=before_png,
                after_png=after_png,
                gemma_client=gemma_client,
                analyze_with_ai=analyze_with_ai,
            )

        updated_results = sorted(
            [*(r for r in record.audit.results if r.control_id != control_id), new_result],
            key=lambda item: item.control_id,
        )
        updated_plans = [
            *(p for p in record.audit.plans if p.control_id != control_id),
            merged_plan,
        ]
        updated_plans.sort(key=lambda item: item.control_id)
        totals = compute_audit_totals(len(scan_record.scan.controls), updated_results, record.audit.missing)
        updated_audit = record.audit.model_copy(
            update={
                "results": updated_results,
                "plans": updated_plans,
                "totals": totals,
                "done": len(updated_results),
                "message": format_audit_summary(totals),
            }
        )
        store.save_audit(updated_audit, record.scan_id, record.owner_hash)
        return updated_audit
    except TimeoutError as exc:
        raise ApiErrorException(
            503,
            "timeout",
            f"Control retest timed out after {int(timeout_seconds)} seconds.",
        ) from exc
    finally:
        store.release_slot(slot_id)
