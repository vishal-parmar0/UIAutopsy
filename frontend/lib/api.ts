import type {
  Audit,
  AuthCredentials,
  ChatResponse,
  ChatTurn,
  FixMode,
  FixResponse,
  HealthResponse,
  PageSection,
  ScanJobStatus,
  ScanResponse,
  Step,
} from "./types";

const RAW_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const API_BASE = RAW_BASE.replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function shouldShowSampleLink(code?: string, status?: number): boolean {
  if (!code && !status) return false;
  if (["wrong_code", "invalid_key", "limit_reached", "busy", "quota_finished", "rate_limited"].includes(code || "")) {
    return true;
  }
  return status === 401 || status === 429 || status === 503;
}

function assertSafeTransportForUserKey(): void {
  if (typeof window === "undefined") return;
  const host = window.location.hostname;
  const isLocal = host === "localhost" || host === "127.0.0.1" || host === "::1";
  const targetIsHttps = API_BASE.startsWith("https://");
  const targetIsLocal = API_BASE.startsWith("http://localhost") || API_BASE.startsWith("http://127.0.0.1");
  if (!isLocal && window.location.protocol !== "https:") {
    throw new ApiError(400, "insecure_transport", "Visitor API keys require HTTPS. Open this site over HTTPS before entering your key.");
  }
  if (!targetIsHttps && !targetIsLocal) {
    throw new ApiError(400, "insecure_transport", "Backend URL must use HTTPS when sending a visitor Gemma API key.");
  }
}

function buildAuthHeaders(auth: AuthCredentials, extra?: Record<string, string>): Record<string, string> {
  const value = auth.value.trim();
  const headers: Record<string, string> = { ...(extra || {}) };
  if (auth.mode === "user_key") {
    assertSafeTransportForUserKey();
    headers["X-User-Gemma-Key"] = value;
  } else {
    headers["X-Access-Code"] = value;
  }
  return headers;
}

async function parseError(resp: Response): Promise<ApiError> {
  try {
    const data = await resp.json();
    if (data && data.error && typeof data.error.message === "string") {
      return new ApiError(resp.status, data.error.code || "error", data.error.message);
    }
  } catch {
    // Ignore non-JSON bodies
  }
  return new ApiError(resp.status, "http_error", `Request failed with status ${resp.status}.`);
}

export async function checkHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const resp = await fetch(`${API_BASE}/health`, { signal, cache: "no-store" });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function runScan(params: {
  auth: AuthCredentials;
  url: string;
  images: File[];
  requirements: string;
  section?: PageSection;
  batchOffset?: number;
}): Promise<ScanResponse> {
  const form = new FormData();
  form.append("url", params.url.trim());
  params.images.forEach((img) => form.append("images", img));
  form.append("requirements", params.requirements.trim());
  form.append("section", params.section || "full");
  form.append("batch_offset", String(params.batchOffset || 0));

  const resp = await fetch(`${API_BASE}/scan`, {
    method: "POST",
    headers: buildAuthHeaders(params.auth),
    body: form,
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function startScanJob(params: {
  auth: AuthCredentials;
  url: string;
  images: File[];
  requirements: string;
  section?: PageSection;
  batchOffset?: number;
}): Promise<ScanJobStatus> {
  const form = new FormData();
  form.append("url", params.url.trim());
  params.images.forEach((img) => form.append("images", img));
  form.append("requirements", params.requirements.trim());
  form.append("section", params.section || "full");
  form.append("batch_offset", String(params.batchOffset || 0));

  const resp = await fetch(`${API_BASE}/scans`, {
    method: "POST",
    headers: buildAuthHeaders(params.auth),
    body: form,
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function getScanJob(params: {
  auth: AuthCredentials;
  scanId: string;
}): Promise<ScanJobStatus> {
  const resp = await fetch(`${API_BASE}/scans/${encodeURIComponent(params.scanId)}`, {
    headers: buildAuthHeaders(params.auth),
    cache: "no-store",
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function createAudit(params: {
  auth: AuthCredentials;
  scanId: string;
  controlIds: number[];
  expectedOverrides?: Record<number, string>;
  purposeOverrides?: Record<number, string>;
  setupStepsOverrides?: Record<number, Step[]>;
}): Promise<{ audit_id: string }> {
  const resp = await fetch(`${API_BASE}/audits`, {
    method: "POST",
    headers: buildAuthHeaders(params.auth, { "Content-Type": "application/json" }),
    body: JSON.stringify({
      scan_id: params.scanId,
      control_ids: params.controlIds,
      expected_overrides: params.expectedOverrides || {},
      purpose_overrides: params.purposeOverrides || {},
      setup_steps_overrides: params.setupStepsOverrides || {},
    }),
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function getAudit(params: {
  auth: AuthCredentials;
  auditId: string;
}): Promise<Audit> {
  const resp = await fetch(`${API_BASE}/audits/${encodeURIComponent(params.auditId)}`, {
    headers: buildAuthHeaders(params.auth),
    cache: "no-store",
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function cancelAudit(params: {
  auth: AuthCredentials;
  auditId: string;
}): Promise<Audit> {
  const resp = await fetch(`${API_BASE}/audits/${encodeURIComponent(params.auditId)}/cancel`, {
    method: "POST",
    headers: buildAuthHeaders(params.auth),
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function retestControl(params: {
  auth: AuthCredentials;
  auditId: string;
  controlId: number;
  purpose?: string;
  expectedChange?: string;
  setupSteps?: Step[];
}): Promise<Audit> {
  const resp = await fetch(`${API_BASE}/audits/${encodeURIComponent(params.auditId)}/retest`, {
    method: "POST",
    headers: buildAuthHeaders(params.auth, { "Content-Type": "application/json" }),
    body: JSON.stringify({
      control_id: params.controlId,
      purpose: params.purpose,
      expected_change: params.expectedChange,
      setup_steps: params.setupSteps,
    }),
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function fetchProtectedImageUrl(params: {
  auth: AuthCredentials;
  runId: string;
  imageName: string;
}): Promise<string> {
  const resp = await fetch(
    `${API_BASE}/audits/${encodeURIComponent(params.runId)}/images/${encodeURIComponent(params.imageName)}`,
    {
      headers: buildAuthHeaders(params.auth),
    }
  );
  if (!resp.ok) throw await parseError(resp);
  const blob = await resp.blob();
  return URL.createObjectURL(blob);
}

export async function requestGemmaFix(params: {
  auth: AuthCredentials;
  mode: FixMode;
  auditId?: string;
  controlIds?: number[];
  note: string;
  images?: File[];
  codeFiles?: File[];
}): Promise<FixResponse> {
  const form = new FormData();
  form.append("mode", params.mode);
  if (params.auditId) form.append("audit_id", params.auditId);
  form.append("control_ids", JSON.stringify(params.controlIds || []));
  form.append("note", params.note.trim());
  (params.images || []).forEach((f) => form.append("images", f));
  (params.codeFiles || []).forEach((f) => form.append("code_files", f));

  const resp = await fetch(`${API_BASE}/fixes`, {
    method: "POST",
    headers: buildAuthHeaders(params.auth),
    body: form,
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function sendChatMessage(params: {
  auth: AuthCredentials;
  message: string;
  history: ChatTurn[];
  auditId?: string;
  scanId?: string;
  selectedControlId?: number | null;
  images?: File[];
  codeFiles?: File[];
}): Promise<ChatResponse> {
  const form = new FormData();
  form.append("message", params.message.trim());
  form.append(
    "history",
    JSON.stringify(
      params.history
        .filter((h) => !h.error)
        .slice(-8)
        .map((h) => ({ role: h.role, text: h.text }))
    )
  );
  if (params.auditId) form.append("audit_id", params.auditId);
  if (params.scanId) form.append("scan_id", params.scanId);
  if (params.selectedControlId !== null && params.selectedControlId !== undefined) {
    form.append("selected_control_id", String(params.selectedControlId));
  }
  (params.images || []).forEach((f) => form.append("images", f));
  (params.codeFiles || []).forEach((f) => form.append("code_files", f));

  const resp = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: buildAuthHeaders(params.auth),
    body: form,
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}
