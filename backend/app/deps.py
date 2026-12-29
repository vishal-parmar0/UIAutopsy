"""Shared FastAPI dependencies for authentication, ownership, and rate limiting."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from fastapi import Request

from app.config import ALLOWED_GEMMA_MODELS, Settings
from app.errors import ApiErrorException
from app.security import (
    RateLimiter,
    check_access_code,
    check_owner_hash,
    compute_owner_hash,
    extract_client_ip,
    validate_user_gemma_key,
)
from app.store import MemoryStore


@dataclass(frozen=True)
class AuthContext:
    """Verified per-request caller context; raw key is excluded from repr()."""

    mode: Literal["code", "user_key"]
    owner_hash: str
    gemma_key: str | None = field(default=None, repr=False)


def _get_settings(request: Request) -> Settings:
    return request.app.state.settings


def _get_store(request: Request) -> MemoryStore:
    return request.app.state.store


def _is_https_request(request: Request, settings: Settings) -> bool:
    if request.url.scheme.lower() == "https":
        return True
    if settings.trust_proxy_headers:
        forwarded_proto = request.headers.get("x-forwarded-proto", "")
        if forwarded_proto:
            # Trust only the proxy-appended rightmost hop.
            last_hop = forwarded_proto.split(",")[-1].strip().lower()
            return last_hop == "https"
    return False


def _enforce_rate_limit(request: Request, limiter: RateLimiter) -> None:
    settings = _get_settings(request)
    client_host = request.client.host if request.client is not None else None
    client_ip = extract_client_ip(
        client_host,
        request.headers,
        trust_proxy_headers=settings.trust_proxy_headers,
    )
    if not limiter.allow(client_ip):
        raise ApiErrorException(
            429,
            "rate_limited",
            "Too many requests. Please wait a moment and try again.",
        )


def resolve_auth(request: Request) -> AuthContext:
    """Validate BYOK header or shared access code and derive HMAC owner_hash."""
    settings = _get_settings(request)
    store = _get_store(request)

    user_key = (request.headers.get("x-user-gemma-key") or "").strip()
    if user_key:
        if settings.require_https_for_byok and not _is_https_request(request, settings):
            raise ApiErrorException(
                400,
                "insecure_transport",
                "HTTPS is required when sending your own Gemma API key.",
            )
        if not validate_user_gemma_key(user_key):
            raise ApiErrorException(
                401,
                "invalid_key",
                "Your Gemma API key must be at least 10 characters with no whitespace.",
            )
        owner_hash = compute_owner_hash(store.owner_secret, "user_key", user_key)
        return AuthContext(mode="user_key", owner_hash=owner_hash, gemma_key=user_key)

    provided_code = (
        request.headers.get("x-access-code")
        or request.headers.get("x-access-password")
        or ""
    ).strip()

    if not provided_code:
        raise ApiErrorException(
            401,
            "wrong_code",
            "An access code or your own Gemma API key is required.",
        )

    if not settings.access_code:
        raise ApiErrorException(
            503,
            "server_misconfigured",
            "Shared access code mode is not configured. Provide your own Gemma API key.",
        )

    if not check_access_code(provided_code, settings.access_code):
        raise ApiErrorException(401, "wrong_code", "Invalid access code.")

    owner_hash = compute_owner_hash(store.owner_secret, "code", provided_code)
    return AuthContext(mode="code", owner_hash=owner_hash, gemma_key=None)


def require_write_auth(request: Request) -> AuthContext:
    """Apply write-endpoint rate limit before validating caller credentials."""
    _enforce_rate_limit(request, request.app.state.write_limiter)
    return resolve_auth(request)


def require_read_auth(request: Request) -> AuthContext:
    """Apply read-endpoint rate limit before validating caller credentials."""
    _enforce_rate_limit(request, request.app.state.read_limiter)
    return resolve_auth(request)


def resolve_requested_model(request: Request, settings: Settings) -> str:
    """Validate optional X-Gemma-Model header strictly against ALLOWED_GEMMA_MODELS."""
    requested = (request.headers.get("x-gemma-model") or "").strip()
    if not requested:
        return settings.gemma_model
    if requested not in ALLOWED_GEMMA_MODELS:
        allowed = ", ".join(ALLOWED_GEMMA_MODELS)
        raise ApiErrorException(
            422,
            "invalid_data",
            f"Unsupported Gemma model {requested!r}. Allowed: {allowed}.",
        )
    return requested


def assert_owner(auth: AuthContext, expected_owner_hash: str) -> None:
    """Verify resource ownership using fail-closed constant-time HMAC check."""
    if not check_owner_hash(auth.owner_hash, expected_owner_hash):
        raise ApiErrorException(
            403,
            "owner_mismatch",
            "This resource belongs to a different access code or API key.",
        )
