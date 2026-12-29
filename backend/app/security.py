"""Security utilities: SSRF validation, credential checks, HMAC ownership, rate limits."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import socket
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from pathlib import Path
from urllib.parse import urlsplit

from app.config import MAX_URL_LENGTH

SAFE_IMAGE_NAME_RE = re.compile(r"^[a-f0-9]{16,64}\.(png|jpg|jpeg|webp)$")

BLOCKED_METADATA_HOSTS: frozenset[str] = frozenset(
    {
        "metadata.google.internal",
        "metadata.goog",
    }
)

BLOCKED_METADATA_IPS: frozenset[ipaddress.IPv4Address | ipaddress.IPv6Address] = frozenset(
    {
        ipaddress.ip_address("169.254.169.254"),
        ipaddress.ip_address("100.100.100.200"),
        ipaddress.ip_address("fd00:ec2::254"),
    }
)

CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")

_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}")
_SENSITIVE_KEY_RE = re.compile(
    r"(?i)(token|secret|password|passwd|api[_-]?key|auth|cookie|session|jwt|credential)"
)

ResolverFn = Callable[[str, int], list[str]]


class UrlValidationError(ValueError):
    """Raised when a target or sub-request URL fails SSRF safety checks."""


def _default_resolver(hostname: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
    return [str(info[4][0]) for info in infos if info[4]]


def _is_ip_blocked(raw_ip: str, *, allow_local: bool) -> tuple[bool, str]:
    try:
        addr = ipaddress.ip_address(raw_ip.split("%", 1)[0])
    except ValueError:
        return True, "Host resolved to an invalid IP address."

    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    if addr in BLOCKED_METADATA_IPS:
        return True, "Cloud metadata IP addresses are blocked."
    if addr.is_loopback:
        if allow_local:
            return False, ""
        return True, "Loopback addresses are blocked unless ALLOW_LOCAL=true."
    if addr.is_link_local:
        return True, "Link-local addresses are blocked."
    if addr.is_private:
        return True, "Private network addresses are blocked."
    if addr.is_multicast or addr.is_reserved or addr.is_unspecified:
        return True, "Reserved, multicast, or unspecified addresses are blocked."
    if isinstance(addr, ipaddress.IPv4Address) and addr in CGNAT_NETWORK:
        return True, "Carrier-grade NAT addresses are blocked."
    return False, ""


def validate_url(
    url: str,
    *,
    allow_local: bool = False,
    resolver: ResolverFn | None = None,
) -> str:
    """Validate an HTTP/HTTPS target URL against SSRF, metadata, and private IP rules."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise UrlValidationError("Target URL is required.")
    if len(cleaned) > MAX_URL_LENGTH:
        raise UrlValidationError(f"Target URL exceeds {MAX_URL_LENGTH} characters.")
    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise UrlValidationError("Target URL contains invalid whitespace or control characters.")

    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UrlValidationError("Only http:// and https:// URLs are allowed.")
    if parsed.username is not None or parsed.password is not None:
        raise UrlValidationError("URLs containing embedded credentials are not allowed.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise UrlValidationError("Target URL must include a valid hostname.")
    if hostname in BLOCKED_METADATA_HOSTS:
        raise UrlValidationError("Cloud metadata hostnames are blocked.")

    try:
        port = parsed.port if parsed.port is not None else (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise UrlValidationError("Target URL contains an invalid port.") from exc

    is_localhost_name = hostname == "localhost" or hostname.endswith(".localhost")
    if is_localhost_name and not allow_local:
        raise UrlValidationError("Localhost targets are blocked unless ALLOW_LOCAL=true.")

    # Direct IP literal check before DNS resolution.
    try:
        ipaddress.ip_address(hostname)
        blocked, reason = _is_ip_blocked(hostname, allow_local=allow_local)
        if blocked:
            raise UrlValidationError(reason)
        return cleaned
    except ValueError as exc:
        if isinstance(exc, UrlValidationError):
            raise

    resolve = resolver if resolver is not None else _default_resolver
    try:
        resolved_ips = resolve(hostname, port)
    except OSError as exc:
        raise UrlValidationError(f"Could not resolve hostname {hostname!r}.") from exc

    if not resolved_ips:
        raise UrlValidationError(f"Hostname {hostname!r} did not resolve to any IP address.")

    for ip_str in resolved_ips:
        blocked, reason = _is_ip_blocked(ip_str, allow_local=allow_local)
        if blocked:
            raise UrlValidationError(reason)

    return cleaned


def check_access_code(provided: str, expected: str) -> bool:
    """Compare access codes in constant time; fail closed when either is empty."""
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def validate_user_gemma_key(key: str) -> bool:
    """Validate BYOK Gemma key format: >= 10 chars and zero whitespace."""
    if not key or len(key) < 10:
        return False
    return not any(ch.isspace() for ch in key)


def compute_owner_hash(secret: bytes, mode: str, credential: str) -> str:
    """Derive a non-reversible per-process HMAC-SHA256 owner hash."""
    if not secret or not mode or not credential:
        raise ValueError("secret, mode, and credential must be non-empty.")
    message = f"{mode}:{credential}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def check_owner_hash(provided_hash: str, expected_hash: str) -> bool:
    """Verify ownership in constant time; strictly fail closed on empty hashes."""
    if not provided_hash or not expected_hash:
        return False
    return hmac.compare_digest(provided_hash.encode("utf-8"), expected_hash.encode("utf-8"))


def is_safe_image_name(name: str) -> bool:
    """Allow strictly lowercase hex filenames with safe image extensions."""
    return bool(name and SAFE_IMAGE_NAME_RE.fullmatch(name))


def sanitize_filename(name: str | None) -> str:
    """Strip directory traversal components and control characters from upload names."""
    if not name:
        return "upload"
    cleaned = Path(name.replace("\\", "/")).name.strip()
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", cleaned)
    return cleaned or "upload"


def is_sensitive_key(key: str) -> bool:
    """Check whether a storage/config key name likely holds a secret."""
    return bool(key and _SENSITIVE_KEY_RE.search(key))


def redact_sensitive_text(value: str) -> str:
    """Redact JWT-like and Bearer tokens from untrusted strings before storage/logging."""
    redacted = _JWT_RE.sub("[redacted]", value)
    return _BEARER_RE.sub("Bearer [redacted]", redacted)


def _valid_ip_or_none(candidate: str | None) -> str | None:
    if not candidate:
        return None
    stripped = candidate.strip()
    try:
        return str(ipaddress.ip_address(stripped))
    except ValueError:
        return None


def extract_client_ip(
    client_host: str | None,
    headers: Mapping[str, str],
    *,
    trust_proxy_headers: bool = False,
) -> str:
    """Extract client IP, ignoring proxy headers unless explicitly trusted.

    When trust_proxy_headers=True behind a single reverse proxy (e.g., Render/Railway),
    the rightmost valid IP from X-Forwarded-For is selected so clients cannot bypass
    rate limits by prepending spoofed addresses.
    """
    direct_ip = (client_host or "").strip() or "unknown"
    if not trust_proxy_headers:
        return direct_ip

    lowered = {k.lower(): v for k, v in headers.items()}
    xff = lowered.get("x-forwarded-for", "")
    if xff:
        for part in reversed(xff.split(",")):
            parsed = _valid_ip_or_none(part)
            if parsed is not None:
                return parsed

    real_ip = _valid_ip_or_none(lowered.get("x-real-ip"))
    if real_ip is not None:
        return real_ip

    return direct_ip


class RateLimiter:
    """Thread-safe sliding-window in-memory rate limiter keyed by client IP."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: int,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if max_requests < 1 or window_seconds < 1:
            raise ValueError("max_requests and window_seconds must be >= 1.")
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock if clock is not None else time.monotonic
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}
        self._last_prune = self._clock()

    def allow(self, key: str) -> bool:
        """Record a request for key and return True if within the sliding window cap."""
        now = self._clock()
        cutoff = now - self.window_seconds
        bucket_key = key or "unknown"
        with self._lock:
            if now - self._last_prune >= self.window_seconds:
                self._prune_locked(cutoff)
                self._last_prune = now

            bucket = self._hits.get(bucket_key)
            if bucket is None:
                bucket = deque()
                self._hits[bucket_key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                return False

            bucket.append(now)
            return True

    def _prune_locked(self, cutoff: float) -> None:
        stale_keys = [
            key
            for key, bucket in self._hits.items()
            if not bucket or bucket[-1] <= cutoff
        ]
        for key in stale_keys:
            del self._hits[key]
