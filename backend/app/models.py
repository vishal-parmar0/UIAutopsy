from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator


class Box(BaseModel):
    x: float
    y: float
    w: float
    h: float


class Control(BaseModel):
    id: int
    role: str
    name: str
    box: Box
    locator: str
    disabled: bool = False
    tag: str = "button"
    href: str | None = None
    input_type: str | None = None


class Step(BaseModel):
    kind: Literal["click", "type"]
    control_id: int
    text: str | None = None

    @field_validator("text")
    @classmethod
    def clean_step_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value[:120]


class Plan(BaseModel):
    control_id: int
    purpose: str = ""
    expected_change: str = ""
    setup_steps: list[Step] = Field(default_factory=list)
    risky: bool = False


class Result(BaseModel):
    control_id: int
    status: Literal["works", "broken", "unclear", "missing"]
    decided_by: Literal["code", "ai"]
    reason: str
    before_image: str | None = None
    after_image: str | None = None
    tries: int = 1
    control_name: str | None = None
    control_role: str | None = None
    expected_change: str | None = None
    actions_log: list[str] = Field(default_factory=list)
    diffs: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class PageSlice(BaseModel):
    label: str
    y_offset: int = 0
    image: str


class ScanResponse(BaseModel):
    scan_id: str
    url: str
    page_title: str = ""
    screenshot_image: str | None = None
    slice_images: list[PageSlice] = Field(default_factory=list)
    viewport_width: int = 1280
    viewport_height: int = 720
    page_height: int = 720
    section: Literal["full", "top", "middle", "bottom"] = "full"
    batch_offset: int = 0
    total_available_controls: int = 0
    has_more_controls: bool = False
    controls: list[Control]
    omitted_controls: int = 0
    plans: list[Plan]
    missing: list[str] = Field(default_factory=list)
    gemma_available: bool = True
    warning: str | None = None
    controls_note: str | None = None


class AuditCreateRequest(BaseModel):
    scan_id: str = Field(min_length=8, max_length=128)
    control_ids: list[int] = Field(default_factory=list)
    expected_overrides: dict[int, str] = Field(default_factory=dict)
    purpose_overrides: dict[int, str] = Field(default_factory=dict)
    setup_steps_overrides: dict[int, list[Step]] = Field(default_factory=dict)

    @field_validator("control_ids")
    @classmethod
    def deduplicate_ids(cls, value: list[int]) -> list[int]:
        seen: set[int] = set()
        out: list[int] = []
        for item in value:
            if item not in seen:
                seen.add(item)
                out.append(item)
        return out

    @field_validator("expected_overrides")
    @classmethod
    def clean_overrides(cls, value: dict[int, str]) -> dict[int, str]:
        cleaned: dict[int, str] = {}
        for k, v in value.items():
            text = (v or "").strip()[:320]
            if text:
                cleaned[int(k)] = text
        return cleaned

    @field_validator("purpose_overrides")
    @classmethod
    def clean_purpose_overrides(cls, value: dict[int, str]) -> dict[int, str]:
        cleaned: dict[int, str] = {}
        for k, v in value.items():
            text = (v or "").strip()[:240]
            if text:
                cleaned[int(k)] = text
        return cleaned

    @field_validator("setup_steps_overrides")
    @classmethod
    def clean_setup_steps_overrides(cls, value: dict[int, list[Step]]) -> dict[int, list[Step]]:
        cleaned: dict[int, list[Step]] = {}
        for k, steps in value.items():
            if len(steps) > 6:
                raise ValueError("At most 6 setup steps are allowed per control.")
            cleaned[int(k)] = list(steps)
        return cleaned


class AuditCreateResponse(BaseModel):
    audit_id: str


class ControlRetestRequest(BaseModel):
    control_id: int
    purpose: str | None = None
    expected_change: str | None = None
    setup_steps: list[Step] | None = None

    @field_validator("purpose")
    @classmethod
    def clean_purpose(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()[:240]
        return cleaned or None

    @field_validator("expected_change")
    @classmethod
    def clean_expected(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()[:320]
        return cleaned or None

    @field_validator("setup_steps")
    @classmethod
    def clean_setup_steps(cls, value: list[Step] | None) -> list[Step] | None:
        if value is None:
            return None
        if len(value) > 6:
            raise ValueError("At most 6 setup steps are allowed per control.")
        return list(value)


class AuditTotals(BaseModel):
    found: int = 0
    tested: int = 0
    skipped: int = 0
    works: int = 0
    broken: int = 0
    unclear: int = 0
    missing: int = 0


class Audit(BaseModel):
    id: str
    url: str = ""
    state: Literal["queued", "running", "done", "failed"]
    done: int = 0
    total: int = 0
    message: str = ""
    results: list[Result] = Field(default_factory=list)
    totals: AuditTotals = Field(default_factory=AuditTotals)
    missing: list[str] = Field(default_factory=list)
    controls: list[Control] = Field(default_factory=list)
    plans: list[Plan] = Field(default_factory=list)
    error: str | None = None
    waiting_for_gemma: bool = False


class FixGroup(BaseModel):
    group_title: str
    control_ids: list[int] = Field(default_factory=list)
    summary: str


class FixResponse(BaseModel):
    likely_cause: str
    suggested_change: str
    copy_prompt: str
    grouped_issues: list[FixGroup] = Field(default_factory=list)
    cause_is_guess: bool = True
    model: str = ""


class ScanJobStatus(BaseModel):
    scan_id: str
    state: Literal["queued", "running", "done", "failed"]
    progress: int = 0
    stage: str = ""
    waiting_for_gemma: bool = False
    result: ScanResponse | None = None
    error: str | None = None


class ChatResponse(BaseModel):
    reply: str
    model: str
    used_context: bool = False


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
