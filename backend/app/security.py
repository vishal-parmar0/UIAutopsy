from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import socket
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

CLOUD_METADATA_HOSTS = {
    "metadata.google.internal",
    "metadata.goog",
    "169.254.169.254",
    "100.100.100.200",
    "fd00:ec2::254",
}

CLOUD_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("100.100.100.200"),
    ipaddress.ip_address("fd00:ec2::254"),
}

SAFE_IMAGE_NAME_RE = re.compile(r"^[a-f0-9]{16,64}\.(png|jpg|jpeg|webp)$")


class URLBlockedError(ValueError):
    """Raised when a URL violates SSRF or scheme restrictions."""


def _is_forbidden_ip(
    addr: ipaddress.IPv4Address | ipaddress.IPv6Address,
    allow_local: bool,
) -> bool:
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    if addr in CLOUD_METADATA_IPS:
        return True

    if addr.is_loopback:
        return not allow_local

    if (
        addr.is_private
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    ):
        return True

    # Block CGNAT (100.64.0.0/10) as non-public.
    if isinstance(addr, ipaddress.IPv4Address) and addr in ipaddress.ip_network("100.64.0.0/10"):
        return True

    return False


def validate_url(url: str, *, allow_local: bool = False) -> str:
    """Validate scheme and resolve hostname to block private/internal/metadata targets."""
    raw = (url or "").strip()
    if not raw:
        raise URLBlockedError("URL is required.")
    if len(raw) > 2048:
        raise URLBlockedError("URL is too long.")

    parsed = urlparse(raw)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise URLBlockedError("Only http and https URLs are allowed.")
    if parsed.username or parsed.password:
        raise URLBlockedError("URLs containing credentials are not allowed.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise URLBlockedError("URL must include a valid hostname.")

    if hostname in CLOUD_METADATA_HOSTS:
        raise URLBlockedError("Cloud metadata hosts are blocked.")

    if hostname == "localhost" or hostname.endswith(".localhost"):
        if not allow_local:
            raise URLBlockedError("Localhost URLs are blocked on this server.")
        return raw

    # Direct IP literal check first.
    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if _is_forbidden_ip(ip_obj, allow_local=allow_local):
            raise URLBlockedError(f"Address {hostname} is not allowed.")
        return raw

    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        infos = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise URLBlockedError(f"Could not resolve hostname '{hostname}'.") from exc

    if not infos:
        raise URLBlockedError(f"Could not resolve hostname '{hostname}'.")

    for info in infos:
        ip_str = info[4][0]
        try:
            resolved = ipaddress.ip_address(ip_str)
        except ValueError as exc:
            raise URLBlockedError(f"Invalid resolved address for '{hostname}'.") from exc
        if _is_forbidden_ip(resolved, allow_local=allow_local):
            raise URLBlockedError(
                f"Hostname '{hostname}' resolves to a blocked internal address."
            )

    return raw


def check_access_password(provided: str | None, expected: str) -> bool:
    """Constant-time password check."""
    if not expected:
        return False
    if provided is None:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def compute_owner_hash(secret: bytes, mode: str, credential: str) -> str:
    """One-way HMAC digest so raw visitor keys/codes are never stored in memory."""
    msg = f"{mode}:{credential}".encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def check_owner_hash(provided_hash: str, expected_hash: str) -> bool:
    if not expected_hash:
        return True
    return hmac.compare_digest(provided_hash.encode("utf-8"), expected_hash.encode("utf-8"))


def is_safe_image_name(name: str) -> bool:
    return bool(SAFE_IMAGE_NAME_RE.match(name))


def sanitize_filename_token(token: str) -> str:
    return re.sub(r"[^a-f0-9]", "", token.lower())


class RateLimiter:
    """Simple in-memory per-IP sliding-window rate limiter."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= self.max_requests:
                return False
            dq.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
