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
  tag?: string;
  href?: string | null;
  input_type?: string | null;
}

export interface Step {
  kind: "click" | "type";
  control_id: number;
  text?: string | null;
}

export interface Plan {
  control_id: number;
  purpose: string;
  expected_change: string;
  setup_steps: Step[];
  risky: boolean;
}

export type ResultStatus = "works" | "broken" | "unclear" | "missing";

export interface Result {
  control_id: number;
  status: ResultStatus;
  decided_by: "code" | "ai";
  reason: string;
  before_image?: string | null;
  after_image?: string | null;
  tries: number;
  control_name?: string | null;
  control_role?: string | null;
  expected_change?: string | null;
  actions_log?: string[];
  diffs?: string[];
  errors?: string[];
}

export type PageSection = "full" | "top" | "middle" | "bottom";

export interface PageSlice {
  label: string;
  y_offset: number;
  image: string;
}

export interface ScanResponse {
  scan_id: string;
  url: string;
  page_title: string;
  screenshot_image?: string | null;
  slice_images?: PageSlice[];
  viewport_width: number;
  viewport_height: number;
  page_height?: number;
  section?: PageSection;
  batch_offset?: number;
  total_available_controls?: number;
  has_more_controls?: boolean;
  controls: Control[];
  omitted_controls: number;
  plans: Plan[];
  missing: string[];
  gemma_available: boolean;
  warning?: string | null;
  controls_note?: string | null;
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

export interface Audit {
  id: string;
  url: string;
  state: "queued" | "running" | "done" | "failed";
  done: number;
  total: number;
  message: string;
  results: Result[];
  totals: AuditTotals;
  missing: string[];
  controls: Control[];
  plans: Plan[];
  error?: string | null;
  waiting_for_gemma?: boolean;
}

export interface HealthResponse {
  status: string;
  browser_ready: boolean;
  gemma_model: string;
  gemma_configured: boolean;
  code_enabled?: boolean;
  allow_local: boolean;
  busy: boolean;
}

export interface AuthCredentials {
  mode: "code" | "user_key";
  value: string;
}

export type FixMode = "single" | "all_broken" | "general";

export interface FixGroup {
  group_title: string;
  control_ids: number[];
  summary: string;
}

export interface FixResponse {
  likely_cause: string;
  suggested_change: string;
  copy_prompt: string;
  grouped_issues: FixGroup[];
  cause_is_guess: boolean;
  model: string;
}

export interface ScanJobStatus {
  scan_id: string;
  state: "queued" | "running" | "done" | "failed";
  progress: number;
  stage: string;
  waiting_for_gemma: boolean;
  result?: ScanResponse | null;
  error?: string | null;
}

export interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  model?: string;
  error?: boolean;
  showSampleLink?: boolean;
  retryText?: string;
}

export interface ChatResponse {
  reply: string;
  model: string;
  used_context: boolean;
}
