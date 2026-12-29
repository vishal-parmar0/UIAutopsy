from __future__ import annotations

from typing import Literal

JudgeAnswer = Literal["matches", "does_not_match", "unsure"]
ResultStatus = Literal["works", "broken", "unclear", "missing"]


def map_single_answer(answer: JudgeAnswer) -> ResultStatus:
    if answer == "matches":
        return "works"
    if answer == "does_not_match":
        return "broken"
    return "unclear"


def resolve_judgement(
    first_answer: JudgeAnswer,
    first_reason: str,
    second_answer: JudgeAnswer | None = None,
    second_reason: str | None = None,
) -> tuple[ResultStatus, str, int]:
    """Map Gemma judgement(s) to final status, reason, and try count.

    Rule: if Gemma says does_not_match, repeat once. If the two answers differ -> Unclear.
    """
    if first_answer == "matches":
        return "works", first_reason or "Observed change matches expected behavior.", 1

    if first_answer == "unsure":
        return "unclear", first_reason or "AI could not determine if the change matched.", 1

    # first_answer == "does_not_match"
    if second_answer is None:
        return "unclear", "Initial mismatch could not be confirmed on repeat.", 1

    if second_answer == "does_not_match":
        reason = second_reason or first_reason or "Observed change did not match expected behavior."
        return "broken", f"{reason} (confirmed on repeat)", 2

    return (
        "unclear",
        f"AI judgements disagreed across two tries ({first_answer} vs {second_answer}).",
        2,
    )
