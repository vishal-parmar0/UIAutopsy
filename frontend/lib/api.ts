/**
 * Centralized Phase 3 API client utilities for UIAutopsy.
 * Never persists auth credentials; only sends headers over safe transport.
 * The offline /sample route intentionally does not import this module.
 */

import { API_BASE_URL } from "./constants";
import type {
  ApiErrorBody,
  Audit,
  AuditCreateRequest,
  AuthCredentials,
  ChatResponse,
  ChatTurn,
  ControlRetestRequest,
  FixMode,
  FixResponse,
  HealthResponse,
  ScanJobStatus,
  SectionType,
} from "./types";

const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "::1", "[::1]"]);

const SAMPLE_LINK_STATUSES = new Set([401, 429, 503]);
const SAMPLE_LINK_CODES = new Set([
  "wrong_code",
  "invalid_key",
  "busy",
  "quota_finished",
  "rate_limited",
  "model_unavailable",
  "server_misconfigured",
]);

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export function isLocalHostname(hostname: string): boolean {
  const normalized = hostname.trim().toLowerCase().replace(/\.$/, "");
  return LOCAL_HOSTS.has(normalized) || normalized.endsWith(".localhost");
}

/**
 * Enforce HTTPS before transmitting a visitor's BYOK Gemma API key
 * whenever either the page origin or backend API base is non-local.
 */
export function assertSafeTransportForUserKey(
  apiBaseUrl: string = API_BASE_URL,
  pageOrigin?: string
): void {
  let apiUrl: URL;
  try {
    apiUrl = new URL(apiBaseUrl);
  } catch {
    throw new ApiError(
      400,
      "bad_config",
      "Configured NEXT_PUBLIC_API_URL is not a valid URL."
    );
  }

  const resolvedOrigin =
    pageOrigin ??
    (typeof window !== "undefined" ? window.location.origin : undefined);

  const apiIsLocal = isLocalHostname(apiUrl.hostname);
  if (!apiIsLocal && apiUrl.protocol !== "https:") {
    throw new ApiError(
      400,
      "insecure_transport",
      "HTTPS is required for the backend API when using your own Gemma API key."
    );
  }

  if (resolvedOrigin) {
    let originUrl: URL;
    try {
      originUrl = new URL(resolvedOrigin);
    } catch {
      throw new ApiError(
        400,
        "insecure_transport",
        "Unable to verify page origin transport security."
      );
    }
    const originIsLocal = isLocalHostname(originUrl.hostname);
    if (!originIsLocal && originUrl.protocol !== "https:") {
      throw new ApiError(
        400,
        "insecure_transport",
        "HTTPS is required on this site before sending your own Gemma API key."
      );
    }
  }
}

export function buildAuthHeaders(
  auth: AuthCredentials | null | undefined,
  apiBaseUrl: string = API_BASE_URL,
  pageOrigin?: string
): Record<string, string> {
  if (!auth || !auth.value.trim()) {
    return {};
  }
  const value = auth.value.trim();
  const headers: Record<string, string> = {};
  if (auth.model) {
    headers["X-Gemma-Model"] = auth.model;
  }
  if (auth.mode === "user_key") {
    assertSafeTransportForUserKey(apiBaseUrl, pageOrigin);
    headers["X-User-Gemma-Key"] = value;
    return headers;
  }
  headers["X-Access-Code"] = value;
  return headers;
}

export function shouldShowSampleLink(error: unknown): boolean {
  if (!(error instanceof ApiError)) return false;
  return (
    SAMPLE_LINK_STATUSES.has(error.status) || SAMPLE_LINK_CODES.has(error.code)
  );
}

function isApiErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Record<string, unknown>;
  if (typeof candidate.error !== "object" || candidate.error === null) {
    return false;
  }
  const err = candidate.error as Record<string, unknown>;
  return typeof err.code === "string" && typeof err.message === "string";
}

export async function parseApiError(response: Response): Promise<ApiError> {
  try {
    const body: unknown = await response.json();
    if (isApiErrorBody(body)) {
      return new ApiError(response.status, body.error.code, body.error.message);
    }
  } catch {
    // Non-JSON error response; fall through to safe generic message.
  }
  return new ApiError(
    response.status,
    response.status >= 500 ? "service_unavailable" : "request_failed",
    `Request failed with status ${response.status}.`
  );
}

function buildEndpointUrl(path: string, baseUrl: string = API_BASE_URL): string {
  const normalizedBase = baseUrl.replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${normalizedBase}${normalizedPath}`;
}

export async function requestJson<T>(
  path: string,
  options: {
    method?: "GET" | "POST";
    auth?: AuthCredentials | null;
    body?: unknown;
    signal?: AbortSignal;
    baseUrl?: string;
    pageOrigin?: string;
  } = {}
): Promise<T> {
  const baseUrl = options.baseUrl ?? API_BASE_URL;
  const headers: Record<string, string> = {
    ...buildAuthHeaders(options.auth, baseUrl, options.pageOrigin),
  };

  let body: BodyInit | undefined;
  if (options.body instanceof FormData) {
    body = options.body;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }

  let response: Response;
  try {
    response = await fetch(buildEndpointUrl(path, baseUrl), {
      method: options.method ?? "GET",
      headers,
      body,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      "network_error",
      "Could not reach the UIAutopsy backend. Verify the server is running."
    );
  }

  if (!response.ok) {
    throw await parseApiError(response);
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError(
      response.status,
      "invalid_response",
      "Backend returned an invalid JSON response."
    );
  }
}

export function fetchHealth(options?: {
  probe?: boolean;
  signal?: AbortSignal;
  baseUrl?: string;
}): Promise<HealthResponse> {
  const query = options?.probe ? "?probe=true" : "";
  return requestJson<HealthResponse>(`/health${query}`, {
    method: "GET",
    signal: options?.signal,
    baseUrl: options?.baseUrl,
  });
}

export function startScanJob(params: {
  url: string;
  images: File[];
  requirements?: string;
  section?: SectionType;
  batchOffset?: number;
  auth: AuthCredentials;
  signal?: AbortSignal;
}): Promise<ScanJobStatus> {
  const form = new FormData();
  form.append("url", params.url);
  for (const file of params.images) {
    form.append("images", file);
  }
  if (params.requirements) form.append("requirements", params.requirements);
  form.append("section", params.section ?? "full");
  form.append("batch_offset", String(Math.max(0, params.batchOffset ?? 0)));
  return requestJson<ScanJobStatus>("/scans", {
    method: "POST",
    auth: params.auth,
    body: form,
    signal: params.signal,
  });
}

export function getScanJob(
  scanId: string,
  auth: AuthCredentials,
  signal?: AbortSignal
): Promise<ScanJobStatus> {
  return requestJson<ScanJobStatus>(`/scans/${encodeURIComponent(scanId)}`, {
    method: "GET",
    auth,
    signal,
  });
}

export function createAudit(
  payload: AuditCreateRequest,
  auth: AuthCredentials,
  signal?: AbortSignal
): Promise<{ audit_id: string }> {
  return requestJson<{ audit_id: string }>("/audits", {
    method: "POST",
    auth,
    body: payload,
    signal,
  });
}

export function getAudit(
  auditId: string,
  auth: AuthCredentials,
  signal?: AbortSignal
): Promise<Audit> {
  return requestJson<Audit>(`/audits/${encodeURIComponent(auditId)}`, {
    method: "GET",
    auth,
    signal,
  });
}

export function cancelAudit(
  auditId: string,
  auth: AuthCredentials
): Promise<Audit> {
  return requestJson<Audit>(`/audits/${encodeURIComponent(auditId)}/cancel`, {
    method: "POST",
    auth,
  });
}

export function retestControl(
  auditId: string,
  payload: ControlRetestRequest,
  auth: AuthCredentials
): Promise<Audit> {
  return requestJson<Audit>(`/audits/${encodeURIComponent(auditId)}/retest`, {
    method: "POST",
    auth,
    body: payload,
  });
}

export function generateFixes(params: {
  mode: FixMode;
  auditId?: string | null;
  controlIds?: number[];
  note?: string;
  images?: File[];
  codeFiles?: File[];
  auth: AuthCredentials;
  signal?: AbortSignal;
}): Promise<FixResponse> {
  const form = new FormData();
  form.append("mode", params.mode);
  if (params.auditId) form.append("audit_id", params.auditId);
  form.append("control_ids", JSON.stringify(params.controlIds ?? []));
  if (params.note) form.append("note", params.note);
  for (const img of (params.images ?? []).slice(0, 2)) {
    form.append("images", img);
  }
  for (const code of (params.codeFiles ?? []).slice(0, 3)) {
    form.append("code_files", code);
  }
  return requestJson<FixResponse>("/fixes", {
    method: "POST",
    auth: params.auth,
    body: form,
    signal: params.signal,
  });
}

export function sendChatMessage(params: {
  message: string;
  history: ChatTurn[];
  auditId?: string | null;
  scanId?: string | null;
  selectedControlId?: number | null;
  images?: File[];
  codeFiles?: File[];
  auth: AuthCredentials;
  signal?: AbortSignal;
}): Promise<ChatResponse> {
  const form = new FormData();
  form.append("message", params.message);
  form.append("history", JSON.stringify(params.history.slice(-8)));
  if (params.auditId) form.append("audit_id", params.auditId);
  if (params.scanId) form.append("scan_id", params.scanId);
  if (params.selectedControlId != null) {
    form.append("selected_control_id", String(params.selectedControlId));
  }
  for (const img of (params.images ?? []).slice(0, 2)) {
    form.append("images", img);
  }
  for (const code of (params.codeFiles ?? []).slice(0, 3)) {
    form.append("code_files", code);
  }
  return requestJson<ChatResponse>("/chat", {
    method: "POST",
    auth: params.auth,
    body: form,
    signal: params.signal,
  });
}

const IMAGE_CACHE_LIMIT = 160;
const imageUrlCache = new Map<string, string>();
const inFlightImageFetches = new Map<string, Promise<string>>();

export function clearProtectedImageCache(): void {
  for (const url of imageUrlCache.values()) {
    URL.revokeObjectURL(url);
  }
  imageUrlCache.clear();
  inFlightImageFetches.clear();
}

export async function fetchProtectedImageUrl(
  runId: string,
  imageName: string,
  auth: AuthCredentials,
  baseUrl: string = API_BASE_URL
): Promise<string> {
  const key = `${auth.mode}:${runId}:${imageName}`;
  const cached = imageUrlCache.get(key);
  if (cached) {
    // Refresh insertion order for basic LRU eviction.
    imageUrlCache.delete(key);
    imageUrlCache.set(key, cached);
    return cached;
  }
  const existing = inFlightImageFetches.get(key);
  if (existing) {
    return existing;
  }

  const promise = (async () => {
    const path = `/audits/${encodeURIComponent(runId)}/images/${encodeURIComponent(imageName)}`;
    const response = await fetch(buildEndpointUrl(path, baseUrl), {
      method: "GET",
      headers: buildAuthHeaders(auth, baseUrl),
    });
    if (!response.ok) {
      throw await parseApiError(response);
    }
    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    if (imageUrlCache.size >= IMAGE_CACHE_LIMIT) {
      const oldestKey = imageUrlCache.keys().next().value;
      if (oldestKey) {
        const oldUrl = imageUrlCache.get(oldestKey);
        if (oldUrl) URL.revokeObjectURL(oldUrl);
        imageUrlCache.delete(oldestKey);
      }
    }
    imageUrlCache.set(key, objectUrl);
    return objectUrl;
  })();

  inFlightImageFetches.set(key, promise);
  try {
    return await promise;
  } finally {
    inFlightImageFetches.delete(key);
  }
}
