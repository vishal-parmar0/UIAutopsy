/**
 * Centralized Phase 3 API client utilities for UIAutopsy.
 * Never persists auth credentials; only sends headers over safe transport.
 * The offline /sample route intentionally does not import this module.
 */

import { API_BASE_URL } from "./constants";
import type {
  ApiErrorBody,
  AuthCredentials,
  HealthResponse,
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
  if (auth.mode === "user_key") {
    assertSafeTransportForUserKey(apiBaseUrl, pageOrigin);
    return { "X-User-Gemma-Key": value };
  }
  return { "X-Access-Code": value };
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
