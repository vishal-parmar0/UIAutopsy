"""Aggregate audit totals and honest N-of-M reporting helpers."""

from __future__ import annotations

from app.models import AuditResult, AuditTotals, MissingItem


def compute_audit_totals(
    found_count: int,
    results: list[AuditResult],
    missing: list[MissingItem],
) -> AuditTotals:
    """Compute exact verdict totals without inflating or hiding uncertain results."""
    works = sum(1 for r in results if r.deterministic_verdict.status == "works")
    broken = sum(1 for r in results if r.deterministic_verdict.status == "broken")
    unclear = sum(1 for r in results if r.deterministic_verdict.status == "unclear")
    not_found = sum(1 for r in results if r.deterministic_verdict.status == "not_found")
    tested = len(results)
    skipped = max(0, found_count - tested)

    return AuditTotals(
        found=max(0, found_count),
        tested=tested,
        skipped=skipped,
        works=works,
        broken=broken,
        unclear=unclear,
        not_found=not_found,
        missing=len(missing),
    )


def format_audit_summary(totals: AuditTotals, *, cancelled: bool = False, total_selected: int = 0) -> str:
    """Format honest report headline: always 'N of M tested controls passed.'"""
    base = f"{totals.works} of {totals.tested} tested controls passed."
    if cancelled:
        return f"Cancelled after {totals.tested} of {total_selected} controls ({base[:-1]})."
    return base
