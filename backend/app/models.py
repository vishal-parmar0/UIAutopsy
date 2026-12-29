"""Pydantic v2 domain, request, and response schemas for UIAutopsy (Phases 3–7)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import (
    ALLOWED_SECTIONS,
    MAX_CHAT_MESSAGE_LENGTH,
    MAX_SETUP_STEPS,
    MAX_URL_LENGTH,
)

SectionType = Literal["full", "top", "middle", "bottom"]
JobState = Literal["queued", "running", "done", "failed"]
VerdictStatus = Literal["works", "broken", "unclear", "not_found", "missing"]
DecidedBy = Literal["ai", "code"]
ConfidenceLevel = Literal["high", "medium", "low"]
AIAssessmentStatus = Literal["completed", "unavailable", "error", "skipped"]
FixMode = Literal["single", "all_broken", "general"]
StepKind = Literal["click", "type"]
ChatRole = Literal["user", "assistant"]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    """Contract matching docs/API_SPECIFICATION.md for GET /health."""

    status: str
    browser_ready: bool
    screenshot_ok: bool | None
    gemma_model: str
    gemma_configured: bool
    code_enabled: bool
    allow_local: bool
    busy: bool


class Box(BaseModel):
    x: float
    y: float
    w: float
    h: float


class Control(BaseModel):
    id: int = Field(ge=1)
    role: str
    name: str
    box: Box
    locator: str
    disabled: bool = False
    tag: str
    href: str | None = None
    input_type: str | None = None


class SetupStep(BaseModel):
    kind: StepKind
    control_id: int = Field(ge=1)
    text: str = Field(default="", max_length=120)


class Plan(BaseModel):
    control_id: int = Field(ge=1)
    purpose: str = Field(max_length=240)
    expected_change: str = Field(max_length=320)
    setup_steps: list[SetupStep] = Field(default_factory=list, max_length=MAX_SETUP_STEPS)
    risky: bool = False


class MissingItem(BaseModel):
    name: str
    role: str = "control"
    reason: str = ""
    location: str = ""


class SliceImage(BaseModel):
    label: str
    y_offset: int = Field(ge=0)
    image: str


class ScanResponse(BaseModel):
    scan_id: str
    url: str = Field(max_length=MAX_URL_LENGTH)
    page_title: str = ""
    screenshot_image: str
    slice_images: list[SliceImage] = Field(default_factory=list)
    viewport_width: int = 1280
    viewport_height: int = 720
    page_height: int = 720
    section: SectionType = "full"
    batch_offset: int = Field(default=0, ge=0)
    total_available_controls: int = Field(default=0, ge=0)
    has_more_controls: bool = False
    controls: list[Control] = Field(default_factory=list)
    omitted_controls: int = Field(default=0, ge=0)
    offset_reset: bool = False
    plans: list[Plan] = Field(default_factory=list)
    missing: list[MissingItem] = Field(default_factory=list)
    gemma_available: bool = False
    warning: str | None = None
    controls_note: str | None = None

    @field_validator("section")
    @classmethod
    def check_section(cls, value: str) -> str:
        if value not in ALLOWED_SECTIONS:
            raise ValueError(f"section must be one of {ALLOWED_SECTIONS}.")
        return value


class ScanJobStatus(BaseModel):
    scan_id: str
    state: JobState
    progress: int = Field(default=0, ge=0, le=100)
    stage: str = ""
    waiting_for_gemma: bool = False
    result: ScanResponse | None = None
    error: str | None = None
    error_code: str | None = None


class AuditCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scan_id: str = Field(min_length=16, max_length=64)
    control_ids: list[int] = Field(min_length=1)
    expected_overrides: dict[str, str] = Field(default_factory=dict)
    purpose_overrides: dict[str, str] = Field(default_factory=dict)
    setup_steps_overrides: dict[str, list[SetupStep]] = Field(default_factory=dict)
    analyze_with_ai: bool = True

    @field_validator("control_ids")
    @classmethod
    def validate_control_ids(cls, values: list[int]) -> list[int]:
        if any(cid < 1 for cid in values):
            raise ValueError("control_ids must contain positive integers.")
        return values

    @field_validator("setup_steps_overrides")
    @classmethod
    def validate_setup_step_counts(
        cls, mapping: dict[str, list[SetupStep]]
    ) -> dict[str, list[SetupStep]]:
        for key, steps in mapping.items():
            if len(steps) > MAX_SETUP_STEPS:
                raise ValueError(
                    f"setup_steps_overrides[{key!r}] exceeds {MAX_SETUP_STEPS} steps."
                )
        return mapping


class ControlRetestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    control_id: int = Field(ge=1)
    purpose: str | None = Field(default=None, max_length=240)
    expected_change: str | None = Field(default=None, max_length=320)
    setup_steps: list[SetupStep] | None = Field(default=None, max_length=MAX_SETUP_STEPS)
    analyze_with_ai: bool = True


class DeterministicVerdict(BaseModel):
    """Evidence-based deterministic verdict (never overwritten by AI)."""

    status: VerdictStatus
    decided_by: Literal["code"] = "code"
    reason: str
    evidence: list[str] = Field(default_factory=list)
    confidence: ConfidenceLevel = "medium"
    limitations: list[str] = Field(default_factory=list)


class AIAssessment(BaseModel):
    """Separate Gemma 4 assessment complementing (never replacing) deterministic_verdict."""

    status: AIAssessmentStatus
    model: str | None = None
    explanation: str = ""
    what_happened: str = ""
    why_verdict: str = ""
    potential_issue: str = ""
    suggested_fix: str = ""
    technical_guidance: str = ""
    uncertainty: str = ""
    agrees_with_deterministic: bool | None = None
    suggested_status: VerdictStatus | None = None
    disagreement_reason: str | None = None
    error_code: str | None = None
    error_message: str | None = None


class AuditTotals(BaseModel):
    found: int = Field(default=0, ge=0)
    tested: int = Field(default=0, ge=0)
    skipped: int = Field(default=0, ge=0)
    works: int = Field(default=0, ge=0)
    broken: int = Field(default=0, ge=0)
    unclear: int = Field(default=0, ge=0)
    not_found: int = Field(default=0, ge=0)
    missing: int = Field(default=0, ge=0)


class AuditResult(BaseModel):
    control_id: int = Field(ge=1)
    status: VerdictStatus
    decided_by: DecidedBy
    reason: str
    deterministic_verdict: DeterministicVerdict
    ai_assessment: AIAssessment | None = None
    needs_review: bool = False
    interaction_type: str = ""
    initial_url: str = ""
    final_url: str = ""
    duration_ms: int = Field(default=0, ge=0)
    before_image: str | None = None
    after_image: str | None = None
    tries: int = Field(default=1, ge=1)
    diffs: list[str] = Field(default_factory=list)
    setup_diffs: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    blocked_request: bool = False


class Audit(BaseModel):
    id: str
    url: str
    state: JobState
    done: int = Field(default=0, ge=0)
    total: int = Field(default=0, ge=0)
    ai_done: int = Field(default=0, ge=0)
    ai_total: int = Field(default=0, ge=0)
    ai_stage: str = ""
    message: str = ""
    results: list[AuditResult] = Field(default_factory=list)
    totals: AuditTotals = Field(default_factory=AuditTotals)
    missing: list[MissingItem] = Field(default_factory=list)
    controls: list[Control] = Field(default_factory=list)
    plans: list[Plan] = Field(default_factory=list)
    error: str | None = None
    waiting_for_gemma: bool = False


class GroupedIssue(BaseModel):
    group_title: str
    control_ids: list[int] = Field(default_factory=list)
    summary: str


class FixResponse(BaseModel):
    likely_cause: str
    suggested_change: str
    copy_prompt: str
    grouped_issues: list[GroupedIssue] = Field(default_factory=list)
    cause_is_guess: bool = True
    model: str


class ChatTurn(BaseModel):
    role: ChatRole
    text: str = Field(max_length=MAX_CHAT_MESSAGE_LENGTH)


class ChatResponse(BaseModel):
    reply: str
    model: str
    used_context: bool = False
