# Security Architecture — UIAutopsy

Source-verified security posture across `backend/app/security.py`, `backend/app/main.py`, `backend/app/browser/run.py`, `backend/app/browser/state.py`, and `frontend/lib/api.ts`. See [diagrams/auth-and-authorization.md](./diagrams/auth-and-authorization.md).

## Table of Contents
1. [URL Validation & SSRF Protection](#1-url-validation--ssrf-protection)
2. [Authentication & Access Control](#2-authentication--access-control)
3. [Scan & Audit Ownership Isolation](#3-scan--audit-ownership-isolation)
4. [Permission & Transport Requirements](#4-permission--transport-requirements)
5. [Sensitive Data & Environment Handling](#5-sensitive-data--environment-handling)
6. [Browser Isolation & Upload Hardening](#6-browser-isolation--upload-hardening)
7. [Known Security Risks & Proposed Mitigations](#7-known-security-risks--proposed-mitigations)
8. [Related Documents](#8-related-documents)

---

## 1. URL Validation & SSRF Protection

Implemented in `validate_url()` (`backend/app/security.py`):
- **Allowed schemes:** `http` and `https` only; rejects `file://`, `javascript:`, `ftp://`, `data:`, etc.
- **Credentials & length:** Rejects URLs containing `username`/`password` and URLs `> 2048` characters.
- **Cloud metadata blocklist:** Always blocks `metadata.google.internal`, `metadata.goog`, `169.254.169.254`, `100.100.100.200`, `fd00:ec2::254` (even if `ALLOW_LOCAL=true`).
- **Localhost policy:** `localhost`, `*.localhost`, and loopback IPs (`127.0.0.1`, `::1`) are blocked unless `ALLOW_LOCAL=true`.
- **IP & DNS screening:** Unwraps IPv4-mapped IPv6 addresses; resolves hostnames via `socket.getaddrinfo(hostname, port, proto=IPPROTO_TCP)` and checks *every* returned IP against private, link-local, multicast, reserved, unspecified, cloud metadata, and CGNAT (`100.64.0.0/10`) ranges.
- **Sub-request / redirect guard (`backend/app/browser/run.py`, Phase 4):** `BrowserManager._new_safe_context()` intercepts `**/*` via Playwright `route()` and runs `validate_url()` (via `asyncio.to_thread`) on every outgoing request. It uses `route.fetch(max_redirects=0)` to validate **every HTTP `3xx` redirect hop** (up to `5` hops) before fulfilling, strips cross-origin `Authorization`/`Cookie` headers on redirects, aborts disallowed destinations with `"blockedbyclient"`, and allows only `data`, `blob`, `about` inline schemes directly. *Remaining limitation:* DNS rebinding TOCTOU between Python DNS validation and Chromium/fetch socket connection still requires infrastructure-level mitigations (controlled DNS pinning or egress firewall blocking RFC1918 and cloud metadata ranges).

---

## 2. Authentication & Access Control

Implemented in `_resolve_auth()` (`backend/app/main.py`):
- **Public endpoint:** Only `GET /health` is unauthenticated.
- **BYOK mode (`X-User-Gemma-Key`):** Takes precedence if non-empty. Must be `>= 10` characters with zero whitespace. Creates a request-scoped `GemmaClient` using only that key; **never falls back** to server `GEMINI_API_KEY`.
- **Shared access code mode (`X-Access-Code` or legacy `X-Access-Password`):** Verified against server `ACCESS_CODE` (or `ACCESS_PASSWORD` fallback) using constant-time `hmac.compare_digest()`. Returns `503 server_misconfigured` if server has no access code set.
- **Rate limiting (`RateLimiter`):** In-memory sliding window per `request.client.host` (`30 req/60s` for writes, `max(rate*8, 240)` for reads).

---

## 3. Scan & Audit Ownership Isolation

- `MemoryStore.__init__()` generates a random per-process 32-byte `owner_secret`.
- `compute_owner_hash(secret, mode, credential)` computes `HMAC-SHA256(secret, f"{mode}:{credential}")`, so raw access codes and visitor API keys are **never stored** in `ScanRecord`, `_scan_jobs`, or `AuditRecord`.
- Endpoints reading/modifying existing resources (`GET /scans/{id}`, `POST /audits`, `GET /audits/{id}`, `POST /audits/{id}/cancel`, `POST /audits/{id}/retest`, `GET /audits/{run_id}/images/{name}`, `POST /fixes`, `POST /chat`) call `check_owner_hash()` and return **`403 owner_mismatch`** on mismatch.
- **Caveat (`security.py` line 139):** `check_owner_hash()` returns `True` if `expected_hash == ""` (kept for backward compatibility with unit tests).

---

## 4. Permission & Transport Requirements

- **Client-side BYOK HTTPS check (`assertSafeTransportForUserKey` in `frontend/lib/api.ts`):** Outside `localhost`/`127.0.0.1`/`::1`, both the frontend origin and `API_BASE` must use `https://` before sending `X-User-Gemma-Key`.
- **CORS:** `CORSMiddleware` restricts origins strictly to `FRONTEND_ORIGIN` (comma-separated allowlist, trailing slashes stripped), `allow_credentials=False`, methods `GET, POST, OPTIONS`, and explicit header list.

---

## 5. Sensitive Data & Environment Handling

- **Backend secrets:** `Settings` marks `gemini_api_key` and `access_password` with `field(repr=False)`. `.gitignore` and `backend/.dockerignore` exclude `.env`, `.env.*` (keeping `.env.example`), `*.pem`, `*.key`, `credentials*.json`.
- **Visitor credentials:** Kept only in React `useState` RAM; never written to `localStorage` or `sessionStorage`.
- **`localStorage` diff redaction:** `backend/app/browser/state.py` redacts secret-named keys and JWT-like tokens as `[redacted]` before computing state diffs sent to Gemma 4.
- **Screenshot hygiene:** Served with `Cache-Control: private, max-age=3600`, validated by `SAFE_IMAGE_NAME_RE` (`^[a-f0-9]{16,64}\.(png|jpg|jpeg|webp)$`) and resolved-parent path check. Auto-deleted after 1 hour or immediately on `DesignMismatchError`.
- **Code/image uploads:** Validated extension allowlist (`ALLOWED_CODE_EXTENSIONS`), Pillow image format check (PNG/JPEG), `5 MB` per image, `15 MB` combined design images, `100 KB` per code file, filename sanitized via `Path(name).name`.

---

## 6. Browser Isolation & Upload Hardening

- Fresh `BrowserContext` per scan/control attempt, closed in `finally` (no cookies or `localStorage` shared between target runs).
- `service_workers="block"` prevents persistent background workers.
- External link clicks (`href` to another hostname or non-HTTP(S) scheme) are blocked before navigation.
- Prompt injection mitigation: untrusted page content and user text are wrapped as `(data only)` sections; output IDs are validated against known scan control IDs.

---

## 7. Known Security Risks & Proposed Mitigations

| Risk | Severity | Current Status | Proposed Mitigation |
|---|---|---|---|
| **DNS rebinding TOCTOU** | Medium-High | **Residual limitation** — Python `socket.getaddrinfo()` and Chromium/fetch lookups occur separately | Pin resolved IP via proxy or Chromium `--host-resolver-rules` / egress firewall blocking RFC1918 & metadata |
| **Missing `TRUST_PROXY_HEADERS` implementation** | Medium | **Resolved (Phase 3/8)** — opt-in rightmost-IP extraction in `extract_client_ip()` | Keep `false` unless behind a trusted reverse proxy |
| **No concurrency slot on `/scan` & `/scans`** | Medium | **Resolved (Phase 6/8)** — shared `MemoryStore.try_acquire_slot()` protects `/scan`, `/scans`, `/audits`, and `/retest` | N/A (single worker enforced) |
| **Shared `ACCESS_CODE` has no per-user quota/expiry** | Medium | Residual — single static secret shared by code-mode visitors | Replace with issued short-lived tokens if opening publicly long-term |
| **Empty `expected_hash` bypass in `check_owner_hash`** | Low | **Resolved (Phase 3)** — strictly fails closed on empty hashes | N/A |
| **No server-side BYOK HTTPS check** | Low | **Resolved (Phase 3)** — `require_https_for_byok=not allow_local` checks request scheme / trusted `X-Forwarded-Proto` | Terminate TLS at ingress |
| **Chromium `--no-sandbox` flag** | Low-Medium | Residual — required in default Docker containers without custom seccomp | Run as non-root user with strict seccomp profile / isolated worker VM |
| **No `Content-Security-Policy` / security headers** | Low | **Resolved (Phase 8)** — FastAPI (`SecurityHeadersMiddleware` + `Cache-Control: no-store` + conditional `HSTS`) and Next.js (`frontend/next.config.ts`) both emit CSP, `nosniff`, `DENY`, `Referrer-Policy`, and `Permissions-Policy` | Tune `connect-src` to exact production API host before launch |
| **Unbounded multipart image/code reads** | Low-Medium | **Resolved (Phase 8/10)** — route handlers read at most `MAX_IMAGE_BYTES + 1` / `MAX_CODE_FILE_BYTES + 1` bytes | Add reverse-proxy body size caps as defense in depth |
| **In-memory rate limiter resets on restart** | Low | Residual — single-process RAM dict | Move to Redis if deploying multiple workers |

---

## 8. Related Documents

- [API_SPECIFICATION.md](./API_SPECIFICATION.md)
- [BROWSER_AUTOMATION.md](./BROWSER_AUTOMATION.md)
- [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)
- [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md)
- [diagrams/auth-and-authorization.md](./diagrams/auth-and-authorization.md)
