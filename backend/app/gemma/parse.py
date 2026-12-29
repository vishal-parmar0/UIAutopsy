from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from app.config import MAX_SETUP_STEPS
from app.judge.rules import build_fallback_plan, is_risky_control_heuristic
from app.models import Control, FixGroup, Plan, Step


class RawStep(BaseModel):
    kind: Literal["click", "type"]
    control_id: int
    text: str | None = None


class RawPlan(BaseModel):
    control_id: int
    purpose: str = ""
    expected_change: str = ""
    setup_steps: list[RawStep] = Field(default_factory=list)
    risky: bool = False


class UnderstandPayload(BaseModel):
    design_matches_page: bool = True
    match_confidence: Literal["high", "medium", "low"] = "high"
    mismatch_reason: str = ""
    plans: list[RawPlan] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class JudgePayload(BaseModel):
    answer: Literal["matches", "does_not_match", "unsure"]
    reason: str = ""


class RawFixGroup(BaseModel):
    group_title: str = ""
    control_ids: list[int] = Field(default_factory=list)
    summary: str = ""


class FixPayload(BaseModel):
    likely_cause: str = ""
    suggested_change: str = ""
    copy_prompt: str = ""
    grouped_issues: list[RawFixGroup] = Field(default_factory=list)


class ModelParseError(ValueError):
    """Raised when a model reply cannot be extracted or validated."""


class DesignMismatchError(ValueError):
    """Raised when the uploaded design screenshot clearly does not match the target URL."""


def extract_json_object(text: str) -> dict:
    """Extract the first valid JSON object from raw model output (handles code fences)."""
    raw = (text or "").strip()
    if not raw:
        raise ModelParseError("Model returned an empty response.")

    # Strip ```json ... ``` fences if present.
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL | re.IGNORECASE)
    if fenced:
        candidate = fenced.group(1).strip()
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass

    # Try parsing the whole string directly.
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    # Fall back to slicing between first '{' and last '}'.
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(raw[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError as exc:
            raise ModelParseError(f"Could not parse JSON object: {exc}") from exc

    raise ModelParseError("No JSON object found in model reply.")


def parse_understand_reply(
    text: str,
    controls: list[Control],
) -> tuple[list[Plan], list[str]]:
    """Validate Gemma's understand reply strictly against collected control IDs."""
    obj = extract_json_object(text)
    try:
        payload = UnderstandPayload.model_validate(obj)
    except ValidationError as exc:
        raise ModelParseError(f"Understand schema invalid: {exc.errors()[0]['msg']}") from exc

    if payload.design_matches_page is False and payload.match_confidence in {"high", "medium"}:
        reason = (payload.mismatch_reason or "").strip().replace("\n", " ")[:240]
        raise DesignMismatchError(
            reason or "The uploaded design screenshot appears to be from a different app or page."
        )

    valid_ids = {c.id for c in controls}
    by_id = {c.id: c for c in controls}
    plans_by_id: dict[int, Plan] = {}

    for raw_plan in payload.plans:
        if raw_plan.control_id not in valid_ids:
            # Drop hallucinated IDs strictly per Section 7.
            continue
        cleaned_steps: list[Step] = []
        for s in raw_plan.setup_steps[:MAX_SETUP_STEPS]:
            if s.control_id not in valid_ids:
                continue
            step_text = None
            if s.kind == "type":
                step_text = (s.text or "sample")[:120]
            cleaned_steps.append(Step(kind=s.kind, control_id=s.control_id, text=step_text))
        ctrl = by_id[raw_plan.control_id]
        plans_by_id[raw_plan.control_id] = Plan(
            control_id=raw_plan.control_id,
            purpose=(raw_plan.purpose or "").strip()[:240],
            expected_change=(raw_plan.expected_change or "").strip()[:320],
            setup_steps=cleaned_steps,
            risky=bool(raw_plan.risky) or is_risky_control_heuristic(ctrl),
        )

    # Ensure every collected control has a Plan entry.
    final_plans = [plans_by_id.get(c.id) or build_fallback_plan(c) for c in controls]
    missing = [m.strip()[:120] for m in payload.missing if isinstance(m, str) and m.strip()][:20]
    return final_plans, missing


def parse_judge_reply(text: str) -> JudgePayload:
    obj = extract_json_object(text)
    try:
        payload = JudgePayload.model_validate(obj)
    except ValidationError as exc:
        raise ModelParseError(f"Judge schema invalid: {exc.errors()[0]['msg']}") from exc
    reason = (payload.reason or "").strip().replace("\n", " ")[:280]
    return JudgePayload(answer=payload.answer, reason=reason or "No reason provided.")


def parse_fix_reply(
    text: str,
    valid_control_ids: set[int] | None = None,
    *,
    has_source_code: bool = False,
) -> tuple[str, str, str, list[FixGroup], bool]:
    obj = extract_json_object(text)
    try:
        payload = FixPayload.model_validate(obj)
    except ValidationError as exc:
        raise ModelParseError(f"Fix schema invalid: {exc.errors()[0]['msg']}") from exc

    likely = (payload.likely_cause or "").strip()[:1200]
    suggested = (payload.suggested_change or "").strip()[:1800]
    copy_prompt = (payload.copy_prompt or "").strip()[:4000]

    cause_is_guess = not has_source_code
    if cause_is_guess and likely and "guess" not in likely.lower():
        likely = f"Guess (no source code attached): {likely}"
    if not likely:
        likely = (
            "Guess (no source code attached): Unable to determine exact cause from screenshots alone."
            if cause_is_guess
            else "Unable to determine the exact cause from the provided context."
        )
    if not suggested:
        suggested = "Inspect the event handler and DOM state update for this control."
    if not copy_prompt:
        copy_prompt = suggested

    groups: list[FixGroup] = []
    for g in payload.grouped_issues[:10]:
        cids = [
            cid
            for cid in g.control_ids
            if isinstance(cid, int) and (valid_control_ids is None or cid in valid_control_ids)
        ]
        title = (g.group_title or "").strip()[:120]
        summary = (g.summary or "").strip()[:600]
        if title or summary:
            groups.append(FixGroup(group_title=title or "Related issue", control_ids=cids, summary=summary))

    return likely, suggested, copy_prompt, groups, cause_is_guess
