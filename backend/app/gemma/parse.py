"""Strict JSON extraction and validation for Gemma 4 replies (Phase 7)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from app.config import MAX_SETUP_STEPS
from app.models import AIAssessment, FixResponse, GroupedIssue, MissingItem, Plan, SetupStep, VerdictStatus

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
_VALID_CONFIDENCE = frozenset({"high", "medium", "low"})
_VALID_ASSESSMENT_STATUSES: frozenset[str] = frozenset({"works", "broken", "unclear", "not_found"})


class DesignMismatchError(ValueError):
    """Raised immediately when Gemma 4 determines design reference does not match the live page."""


class GemmaParseError(ValueError):
    """Raised when Gemma 4 output cannot be parsed or fails required schema checks."""


@dataclass(frozen=True)
class UnderstandPayload:
    design_matches_page: bool
    match_confidence: str
    mismatch_reason: str
    plans: list[Plan] = field(default_factory=list)
    missing: list[MissingItem] = field(default_factory=list)


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise GemmaParseError("Gemma 4 returned an empty response.")

    fence_match = _FENCE_RE.search(text)
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise GemmaParseError("Gemma 4 response did not contain a valid JSON object.") from None
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise GemmaParseError("Gemma 4 returned malformed JSON.") from exc

    if not isinstance(parsed, dict):
        raise GemmaParseError("Gemma 4 JSON response must be an object.")
    return parsed


def _clean_str(value: Any, limit: int = 800) -> str:
    if value is None:
        return ""
    if not isinstance(value, (str, int, float, bool)):
        return ""
    return " ".join(str(value).split())[:limit].strip()


def parse_understand_reply(raw_text: str, valid_control_ids: set[int]) -> UnderstandPayload:
    """Validate Gemma 4 understand() output, enforcing the immediate DesignMismatchError gate."""
    data = _extract_json_object(raw_text)

    matches_raw = data.get("design_matches_page", True)
    matches = bool(matches_raw) if isinstance(matches_raw, bool) else True
    confidence = str(data.get("match_confidence") or "low").strip().lower()
    if confidence not in _VALID_CONFIDENCE:
        confidence = "low"
    mismatch_reason = _clean_str(data.get("mismatch_reason"), 320)

    if not matches and confidence in {"high", "medium"}:
        detail = mismatch_reason or "Uploaded design screenshot does not match the scanned page."
        raise DesignMismatchError(f"The uploaded design screenshot does not match this URL ({detail}).")

    plans: list[Plan] = []
    raw_plans = data.get("plans")
    if isinstance(raw_plans, list):
        seen_ids: set[int] = set()
        for entry in raw_plans:
            if not isinstance(entry, dict):
                continue
            cid = entry.get("control_id")
            if not isinstance(cid, int) or isinstance(cid, bool) or cid not in valid_control_ids or cid in seen_ids:
                continue
            seen_ids.add(cid)

            steps: list[SetupStep] = []
            raw_steps = entry.get("setup_steps")
            if isinstance(raw_steps, list):
                for st in raw_steps:
                    if not isinstance(st, dict):
                        continue
                    kind = str(st.get("kind") or "").strip().lower()
                    step_cid = st.get("control_id")
                    if (
                        kind in {"click", "type"}
                        and isinstance(step_cid, int)
                        and not isinstance(step_cid, bool)
                        and step_cid in valid_control_ids
                    ):
                        steps.append(
                            SetupStep(
                                kind=kind,  # type: ignore[arg-type]
                                control_id=step_cid,
                                text=_clean_str(st.get("text"), 120),
                            )
                        )
                    if len(steps) >= MAX_SETUP_STEPS:
                        break

            purpose = _clean_str(entry.get("purpose"), 240) or f"Test control #{cid}"
            expected = _clean_str(entry.get("expected_change"), 320) or "Produces an observable UI change."
            plans.append(
                Plan(
                    control_id=cid,
                    purpose=purpose,
                    expected_change=expected,
                    setup_steps=steps,
                    risky=bool(entry.get("risky", False)),
                )
            )

    missing: list[MissingItem] = []
    raw_missing = data.get("missing")
    if isinstance(raw_missing, list):
        for entry in raw_missing[:30]:
            if not isinstance(entry, dict):
                continue
            item_name = _clean_str(entry.get("name"), 120)
            if not item_name:
                continue
            missing.append(
                MissingItem(
                    name=item_name,
                    role=_clean_str(entry.get("role"), 40) or "control",
                    reason=_clean_str(entry.get("reason"), 240),
                    location=_clean_str(entry.get("location"), 120),
                )
            )

    return UnderstandPayload(
        design_matches_page=matches,
        match_confidence=confidence,
        mismatch_reason=mismatch_reason,
        plans=plans,
        missing=missing,
    )


def parse_ai_assessment_reply(
    raw_text: str,
    *,
    deterministic_status: VerdictStatus,
    model: str,
) -> AIAssessment:
    """Strictly parse Gemma 4 control assessment JSON without altering deterministic verdicts."""
    data = _extract_json_object(raw_text)

    explanation = _clean_str(data.get("explanation"), 1200)
    if not explanation:
        raise GemmaParseError("Gemma 4 assessment JSON is missing a non-empty 'explanation'.")

    raw_suggested = data.get("suggested_status")
    suggested_status: VerdictStatus | None = None
    if raw_suggested is not None:
        cleaned_status = str(raw_suggested).strip().lower()
        if cleaned_status not in _VALID_ASSESSMENT_STATUSES:
            raise GemmaParseError(f"Unsupported suggested_status value: {cleaned_status!r}.")
        suggested_status = cleaned_status  # type: ignore[assignment]

    agrees_raw = data.get("agrees_with_deterministic")
    if isinstance(agrees_raw, bool):
        agrees = agrees_raw
    elif suggested_status is not None:
        agrees = suggested_status == deterministic_status
    else:
        agrees = True

    if suggested_status is not None and suggested_status != deterministic_status:
        agrees = False

    disagreement_reason = _clean_str(data.get("disagreement_reason"), 600) or None
    if not agrees and not disagreement_reason:
        disagreement_reason = (
            f"Gemma 4 suggested '{suggested_status or 'different review'}' "
            f"instead of deterministic verdict '{deterministic_status}'."
        )

    return AIAssessment(
        status="completed",
        model=model,
        explanation=explanation,
        what_happened=_clean_str(data.get("what_happened"), 800),
        why_verdict=_clean_str(data.get("why_verdict"), 800),
        potential_issue=_clean_str(data.get("potential_issue"), 800),
        suggested_fix=_clean_str(data.get("suggested_fix"), 1200),
        technical_guidance=_clean_str(data.get("technical_guidance"), 1000),
        uncertainty=_clean_str(data.get("uncertainty"), 800),
        agrees_with_deterministic=agrees,
        suggested_status=suggested_status,
        disagreement_reason=disagreement_reason,
    )


def parse_fix_reply(
    raw_text: str,
    *,
    valid_control_ids: set[int],
    has_code_snippets: bool,
    model: str,
) -> FixResponse:
    """Validate Gemma 4 /fixes JSON, strip hallucinated IDs, and enforce cause_is_guess."""
    data = _extract_json_object(raw_text)

    likely_cause = _clean_str(data.get("likely_cause"), 1200)
    suggested_change = _clean_str(data.get("suggested_change"), 1800)
    copy_prompt = _clean_str(data.get("copy_prompt"), 2400)
    if not likely_cause or not suggested_change:
        raise GemmaParseError("Gemma 4 fix JSON must include likely_cause and suggested_change.")
    if not copy_prompt:
        copy_prompt = f"Investigate and fix the reported UI control issue:\n{suggested_change}"

    grouped_issues: list[GroupedIssue] = []
    raw_groups = data.get("grouped_issues")
    if isinstance(raw_groups, list):
        for entry in raw_groups[:20]:
            if not isinstance(entry, dict):
                continue
            title = _clean_str(entry.get("group_title"), 160)
            summary = _clean_str(entry.get("summary"), 500)
            if not title:
                continue
            raw_ids = entry.get("control_ids")
            filtered_ids: list[int] = []
            if isinstance(raw_ids, list):
                for cid in raw_ids:
                    if (
                        isinstance(cid, int)
                        and not isinstance(cid, bool)
                        and cid in valid_control_ids
                        and cid not in filtered_ids
                    ):
                        filtered_ids.append(cid)
            grouped_issues.append(
                GroupedIssue(
                    group_title=title,
                    control_ids=filtered_ids,
                    summary=summary,
                )
            )

    raw_guess = data.get("cause_is_guess")
    cause_is_guess = True if not has_code_snippets else bool(raw_guess if isinstance(raw_guess, bool) else True)

    return FixResponse(
        likely_cause=likely_cause,
        suggested_change=suggested_change,
        copy_prompt=copy_prompt,
        grouped_issues=grouped_issues,
        cause_is_guess=cause_is_guess,
        model=model,
    )
