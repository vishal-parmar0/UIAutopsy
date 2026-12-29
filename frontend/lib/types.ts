/**
 * Shared TypeScript API contracts aligned with backend/app/models.py.
 * Phase 0 decision #3: scan_not_found is standardized on HTTP 404.
 */

export type SectionType = "full" | "top" | "middle" | "bottom";
export type JobState = "queued" | "running" | "done" | "failed";
export type VerdictStatus = "works" | "broken" | "unclear" | "missing";
export type DecidedBy = "ai" | "code";
export type FixMode = "single" | "all_broken" | "general";
export type StepKind = "click" | "type";
export type ChatRole = "user" | "assistant";
export type AuthMode = "code" | "user_key";

export interface AuthCredentials {
  mode: AuthMode;
  value: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
  };
}

export interface HealthResponse {
  status: string;
  browser_ready: boolean;
  screenshot_ok: boolean | null;
  gemma_model: string;
  gemma_configured: boolean;
  code_enabled: boolean;
  allow_local: boolean;
  busy: boolean;
}

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface Control {
  id: number;
  role: string;
  name: string;
  box: Box;
  locator: string;
  disabled: boolean;
  tag: string;
  href: string | null;
  input_type: string | null;
}

export interface SetupStep {
  kind: StepKind;
  control_id: number;
  text: string;
}

export interface Plan {
  control_id: number;
  purpose: string;
  expected_change: string;
  setup_steps: SetupStep[];
  risky: boolean;
}

export interface MissingItem {
  name: string;
  role: string;
  reason: string;
  location: string;
}

export interface SliceImage {
  label: string;
  y_offset: number;
  image: string;
}

export interface ScanResponse {
  scan_id: string;
  url: string;
  page_title: string;
  screenshot_image: string;
  slice_images: SliceImage[];
  viewport_width: number;
  viewport_height: number;
  page_height: number;
  section: SectionType;
  batch_offset: number;
  total_available_controls: number;
  has_more_controls: boolean;
  controls: Control[];
  omitted_controls: number;
  plans: Plan[];
  missing: MissingItem[];
  gemma_available: boolean;
  warning: string | null;
  controls_note: string | null;
}

export interface ScanJobStatus {
  scan_id: string;
  state: JobState;
  progress: number;
  stage: string;
  waiting_for_gemma: boolean;
  result: ScanResponse | null;
  error: string | null;
  error_code: string | null;
}

export interface AuditCreateRequest {
  scan_id: string;
  control_ids: number[];
  expected_overrides?: Record<string, string>;
  purpose_overrides?: Record<string, string>;
  setup_steps_overrides?: Record<string, SetupStep[]>;
}

export interface ControlRetestRequest {
  control_id: number;
  purpose?: string | null;
  expected_change?: string | null;
  setup_steps?: SetupStep[] | null;
}

export interface AuditTotals {
  found: number;
  tested: number;
  skipped: number;
  works: number;
  broken: number;
  unclear: number;
  missing: number;
}

export interface AuditResult {
  control_id: number;
  status: VerdictStatus;
  decided_by: DecidedBy;
  reason: string;
  before_image: string | null;
  after_image: string | null;
  tries: number;
  diffs: string[];
  setup_diffs: string[];
  actions: string[];
  errors: string[];
  blocked_request: boolean;
}

export interface Audit {
  id: string;
  url: string;
  state: JobState;
  done: number;
  total: number;
  message: string;
  results: AuditResult[];
  totals: AuditTotals;
  missing: MissingItem[];
  controls: Control[];
  plans: Plan[];
  error: string | null;
  waiting_for_gemma: boolean;
}

export interface GroupedIssue {
  group_title: string;
  control_ids: number[];
  summary: string;
}

export interface FixResponse {
  likely_cause: string;
  suggested_change: string;
  copy_prompt: string;
  grouped_issues: GroupedIssue[];
  cause_is_guess: boolean;
  model: string;
}

export interface ChatTurn {
  role: ChatRole;
  text: string;
}

export interface ChatResponse {
  reply: string;
  model: string;
  used_context: boolean;
}
