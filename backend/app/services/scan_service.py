"""Page scanning orchestration service (Phase 6 deterministic core; Phase 7 AI hook)."""

from __future__ import annotations

import logging
from typing import Any

from app.browser.run import BrowserError, BrowserManager
from app.config import (
    ALLOWED_SECTIONS,
    MAX_CONTROLS,
    MAX_REQUIREMENTS_LENGTH,
    MAX_URL_LENGTH,
)
from app.errors import ApiErrorException
from app.judge.rules import build_fallback_plan
from app.models import MissingItem, Plan, ScanJobStatus, ScanResponse, SectionType, SliceImage
from app.security import UrlValidationError, validate_url
from app.services.uploads import ValidatedImage, validate_design_images
from app.store import MemoryStore

logger = logging.getLogger("uiautopsy.scan")


def validate_scan_inputs(
    *,
    url: str,
    raw_images: list[tuple[str | None, bytes]],
    requirements: str,
    section: str,
    batch_offset: int,
    allow_local: bool,
) -> tuple[str, list[ValidatedImage], str, SectionType, int]:
    """Validate URL, design images, requirements, section, and offset before launching Chromium."""
    cleaned_url = (url or "").strip()
    if len(cleaned_url) > MAX_URL_LENGTH:
        raise ApiErrorException(400, "bad_url", f"URL exceeds {MAX_URL_LENGTH} characters.")
    try:
        safe_url = validate_url(cleaned_url, allow_local=allow_local)
    except UrlValidationError as exc:
        raise ApiErrorException(400, "bad_url", str(exc)) from exc

    cleaned_section = (section or "full").strip().lower()
    if cleaned_section not in ALLOWED_SECTIONS:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"section must be one of {', '.join(ALLOWED_SECTIONS)}.",
        )

    cleaned_req = (requirements or "").strip()
    if len(cleaned_req) > MAX_REQUIREMENTS_LENGTH:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"requirements exceeds {MAX_REQUIREMENTS_LENGTH} characters.",
        )

    validated_images = validate_design_images(raw_images)
    safe_offset = max(0, int(batch_offset))
    return safe_url, validated_images, cleaned_req, cleaned_section, safe_offset  # type: ignore[return-value]


def _map_browser_error(exc: BrowserError) -> ApiErrorException:
    if exc.code == "bad_url":
        return ApiErrorException(400, "bad_url", exc.message)
    if exc.code == "unreachable":
        return ApiErrorException(400, "unreachable", exc.message)
    if exc.code == "timeout":
        return ApiErrorException(503, "timeout", exc.message)
    if exc.code == "browser_unavailable":
        return ApiErrorException(503, "browser_unavailable", exc.message)
    return ApiErrorException(503, "browser_error", exc.message)


async def perform_scan(
    *,
    scan_id: str,
    url: str,
    design_images: list[ValidatedImage],
    requirements: str,
    section: SectionType,
    batch_offset: int,
    owner_hash: str,
    store: MemoryStore,
    browser: BrowserManager,
    gemma_client: Any = None,
    acquire_slot: bool = True,
) -> ScanResponse:
    """Execute one bounded page scan, persist slice PNGs, and optionally run Gemma planning."""
    if acquire_slot and not store.try_acquire_slot(scan_id):
        raise ApiErrorException(
            503,
            "busy",
            "Another scan, audit, or retest is already running. Please wait and try again.",
        )

    def _update_job(progress: int, stage: str, *, waiting_for_gemma: bool = False) -> None:
        existing = store.get_scan_job_with_owner(scan_id)
        if existing is not None:
            store.save_scan_job(
                ScanJobStatus(
                    scan_id=scan_id,
                    state="running",
                    progress=progress,
                    stage=stage,
                    waiting_for_gemma=waiting_for_gemma,
                ),
                owner_hash,
            )

    try:
        _update_job(20, "Opening page in isolated Chromium context...")
        try:
            page_result = await browser.scan_page(
                url,
                section=section,
                batch_offset=batch_offset,
                max_controls=MAX_CONTROLS,
                capture_slices=True,
            )
        except BrowserError as exc:
            store.delete_run_files(scan_id)
            raise _map_browser_error(exc) from exc

        _update_job(55, f"Discovered {len(page_result.controls)} control(s); preparing evidence...")

        # Persist viewport slices under <tmpdir>/uiautopsy/<scan_id>/ (never retained in RAM).
        slice_images: list[SliceImage] = []
        design_image_names: list[str] = []
        for idx, slc in enumerate(page_result.slices):
            ext = "png"
            saved_name = store.save_run_file(scan_id, slc.image_bytes, ext=ext)
            slice_images.append(
                SliceImage(label=slc.label, y_offset=slc.y_offset, image=saved_name)
            )
        for img in design_images:
            ext = "jpg" if img.format == "JPEG" else "png"
            design_image_names.append(store.save_run_file(scan_id, img.data, ext=ext))

        screenshot_image = slice_images[0].image if slice_images else ""
        warning = page_result.warning
        plans: list[Plan] = [build_fallback_plan(ctrl) for ctrl in page_result.controls]
        missing: list[MissingItem] = []
        gemma_available = False

        # Stage B (Phase 7) hook — only runs when a Gemma 4 client is provided.
        if gemma_client is not None:
            _update_job(75, "Running Gemma 4 design check and control planning...", waiting_for_gemma=True)
            try:
                understand_out = await gemma_client.understand(
                    controls=page_result.controls,
                    design_images=[(img.filename, img.data) for img in design_images],
                    page_slices=[(slc.label, slc.image_bytes) for slc in page_result.slices],
                    requirements=requirements,
                )
                gemma_available = True
                if understand_out.plans:
                    plan_by_id = {p.control_id: p for p in understand_out.plans}
                    plans = [
                        plan_by_id.get(ctrl.id, build_fallback_plan(ctrl))
                        for ctrl in page_result.controls
                    ]
                missing = list(understand_out.missing)
            except Exception as exc:
                # Re-raise explicit mismatch or invalid-key API errors after cleaning temp files.
                exc_name = type(exc).__name__
                if exc_name == "DesignMismatchError":
                    store.delete_run_files(scan_id)
                    raise ApiErrorException(422, "design_mismatch", str(exc)) from exc
                if exc_name == "GemmaInvalidKeyError":
                    store.delete_run_files(scan_id)
                    raise ApiErrorException(401, "invalid_key", str(exc)) from exc
                logger.warning("Gemma understand() unavailable (%s); using deterministic plans", exc_name)
                note = "Gemma 4 planning was unavailable; fallback deterministic plans were generated."
                warning = f"{warning} {note}".strip() if warning else note

        scan = ScanResponse(
            scan_id=scan_id,
            url=page_result.final_url or page_result.url,
            page_title=page_result.page_title,
            screenshot_image=screenshot_image,
            slice_images=slice_images,
            viewport_width=page_result.viewport_width,
            viewport_height=page_result.viewport_height,
            page_height=page_result.page_height,
            section=page_result.section,
            batch_offset=page_result.batch_offset,
            total_available_controls=page_result.total_available_controls,
            has_more_controls=page_result.has_more_controls,
            controls=page_result.controls,
            omitted_controls=page_result.omitted_controls,
            offset_reset=page_result.offset_reset,
            plans=plans,
            missing=missing,
            gemma_available=gemma_available,
            warning=warning,
            controls_note=page_result.controls_note,
        )
        store.save_scan(
            scan,
            owner_hash,
            requirements=requirements,
            design_image_names=tuple(design_image_names),
        )
        return scan
    except Exception:
        store.delete_run_files(scan_id)
        raise
    finally:
        if acquire_slot:
            store.release_slot(scan_id)


async def run_scan_job(
    *,
    scan_id: str,
    url: str,
    design_images: list[ValidatedImage],
    requirements: str,
    section: SectionType,
    batch_offset: int,
    owner_hash: str,
    store: MemoryStore,
    browser: BrowserManager,
    gemma_client: Any = None,
) -> None:
    """Background async task wrapper updating ScanJobStatus cleanly on completion or error."""
    try:
        scan = await perform_scan(
            scan_id=scan_id,
            url=url,
            design_images=design_images,
            requirements=requirements,
            section=section,
            batch_offset=batch_offset,
            owner_hash=owner_hash,
            store=store,
            browser=browser,
            gemma_client=gemma_client,
            acquire_slot=False,  # Slot already acquired synchronously in POST /scans.
        )
        store.save_scan_job(
            ScanJobStatus(
                scan_id=scan_id,
                state="done",
                progress=100,
                stage="Scan complete.",
                waiting_for_gemma=False,
                result=scan,
            ),
            owner_hash,
        )
    except ApiErrorException as exc:
        store.save_scan_job(
            ScanJobStatus(
                scan_id=scan_id,
                state="failed",
                progress=100,
                stage="Scan failed.",
                waiting_for_gemma=False,
                error=exc.message,
                error_code=exc.code,
            ),
            owner_hash,
        )
    except Exception as exc:
        logger.error("Unexpected background scan error (%s)", type(exc).__name__)
        store.save_scan_job(
            ScanJobStatus(
                scan_id=scan_id,
                state="failed",
                progress=100,
                stage="Scan failed.",
                waiting_for_gemma=False,
                error="An unexpected error occurred while scanning the target page.",
                error_code="scan_failed",
            ),
            owner_hash,
        )
    finally:
        store.release_slot(scan_id)
