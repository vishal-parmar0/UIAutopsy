"""Unit tests for SSRF validation, credential checks, HMAC ownership, redaction, and rate limits."""

from __future__ import annotations

import pytest

from app.security import (
    RateLimiter,
    UrlValidationError,
    check_access_code,
    check_owner_hash,
    compute_owner_hash,
    extract_client_ip,
    is_safe_image_name,
    is_sensitive_key,
    redact_sensitive_text,
    sanitize_filename,
    validate_url,
    validate_user_gemma_key,
)


def _fake_resolver(mapping: dict[str, list[str]]):
    def _resolve(host: str, _port: int) -> list[str]:
        if host not in mapping:
            raise OSError(f"NXDOMAIN: {host}")
        return mapping[host]

    return _resolve


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "https://user:pass@example.com/",
        "https://example.com/" + "a" * 2050,
        "https://example.com/hello world",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://metadata.goog/",
        "http://169.254.169.254/latest/meta-data/",
        "http://100.100.100.200/latest/meta-data/",
        "http://[fd00:ec2::254]/",
        "http://10.0.0.1/",
        "http://172.16.0.1/",
        "http://192.168.1.1/",
        "http://100.64.0.1/",
        "http://0.0.0.0/",
        "http://224.0.0.1/",
        "http://[::ffff:127.0.0.1]/",
        "http://[::ffff:169.254.169.254]/",
    ],
)
def test_validate_url_blocks_unsafe_targets(url: str) -> None:
    with pytest.raises(UrlValidationError):
        validate_url(url, allow_local=False)


def test_validate_url_allow_local_never_unblocks_metadata() -> None:
    assert validate_url("http://127.0.0.1:4000/broken/index.html", allow_local=True).startswith(
        "http://127.0.0.1:4000"
    )
    assert validate_url("http://localhost:4000/", allow_local=True) == "http://localhost:4000/"
    assert validate_url("http://sub.localhost:4000/", allow_local=True) == "http://sub.localhost:4000/"

    with pytest.raises(UrlValidationError):
        validate_url("http://localhost:4000/", allow_local=False)
    with pytest.raises(UrlValidationError):
        validate_url("http://169.254.169.254/latest/meta-data/", allow_local=True)
    with pytest.raises(UrlValidationError):
        validate_url("http://metadata.google.internal/", allow_local=True)


def test_validate_url_dns_screening() -> None:
    resolver = _fake_resolver(
        {
            "public.example": ["93.184.216.34"],
            "mixed.example": ["93.184.216.34", "10.0.0.5"],
            "empty.example": [],
        }
    )
    assert (
        validate_url("https://public.example/app", resolver=resolver)
        == "https://public.example/app"
    )
    with pytest.raises(UrlValidationError):
        validate_url("https://mixed.example/", resolver=resolver)
    with pytest.raises(UrlValidationError):
        validate_url("https://empty.example/", resolver=resolver)
    with pytest.raises(UrlValidationError):
        validate_url("https://missing.example/", resolver=resolver)


def test_access_code_and_byok_key_validation() -> None:
    assert check_access_code("secret-123", "secret-123") is True
    assert check_access_code("secret-124", "secret-123") is False
    assert check_access_code("", "secret-123") is False
    assert check_access_code("secret-123", "") is False

    assert validate_user_gemma_key("valid-key-12345") is True
    assert validate_user_gemma_key("short") is False
    assert validate_user_gemma_key("has space in key") is False
    assert validate_user_gemma_key("newline\nkey1234") is False


def test_hmac_owner_hash_fails_closed() -> None:
    secret = b"a" * 32
    hash_a = compute_owner_hash(secret, "code", "alpha")
    hash_b = compute_owner_hash(secret, "user_key", "alpha")
    assert hash_a != hash_b
    assert check_owner_hash(hash_a, hash_a) is True
    assert check_owner_hash(hash_a, hash_b) is False
    # Phase 0 decision #2: empty expected or provided hash must fail closed.
    assert check_owner_hash(hash_a, "") is False
    assert check_owner_hash("", hash_a) is False
    assert check_owner_hash("", "") is False


def test_image_name_and_filename_sanitization() -> None:
    valid_name = "0123456789abcdef0123456789abcdef.png"
    assert is_safe_image_name(valid_name) is True
    assert is_safe_image_name("../../etc/passwd") is False
    assert is_safe_image_name("0123456789abcdef.svg") is False
    assert is_safe_image_name("ABCDEF0123456789.png") is False
    assert is_safe_image_name("short.png") is False

    assert sanitize_filename("../../evil/test.png") == "test.png"
    assert sanitize_filename("..\\..\\win\\app.tsx") == "app.tsx"
    assert sanitize_filename("bad\x00name.js") == "badname.js"
    assert sanitize_filename("") == "upload"


def test_redaction_helpers() -> None:
    assert is_sensitive_key("access_token") is True
    assert is_sensitive_key("user_jwt") is True
    assert is_sensitive_key("apiKey") is True
    assert is_sensitive_key("theme_mode") is False

    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    assert "[redacted]" in redact_sensitive_text(f"token={jwt}")
    assert jwt not in redact_sensitive_text(f"token={jwt}")
    assert redact_sensitive_text("Authorization: Bearer abcdefgh12345678") == (
        "Authorization: Bearer [redacted]"
    )


def test_extract_client_ip_proxy_trust() -> None:
    headers = {"X-Forwarded-For": "1.1.1.1, 203.0.113.42", "X-Real-IP": "198.51.100.7"}
    # Default: untrusted proxy headers must be ignored.
    assert extract_client_ip("10.0.0.2", headers, trust_proxy_headers=False) == "10.0.0.2"
    # Trusted single-hop proxy: select rightmost valid IP to prevent spoofing.
    assert extract_client_ip("10.0.0.2", headers, trust_proxy_headers=True) == "203.0.113.42"
    # Skip malformed trailing hop and fall back to valid X-Real-IP / direct host.
    assert (
        extract_client_ip(
            "10.0.0.2",
            {"X-Forwarded-For": "not-an-ip", "X-Real-IP": "198.51.100.7"},
            trust_proxy_headers=True,
        )
        == "198.51.100.7"
    )
    assert (
        extract_client_ip(
            "10.0.0.2",
            {"X-Forwarded-For": "bad", "X-Real-IP": "also-bad"},
            trust_proxy_headers=True,
        )
        == "10.0.0.2"
    )


def test_rate_limiter_sliding_window_and_prune() -> None:
    now = [100.0]
    limiter = RateLimiter(max_requests=2, window_seconds=10, clock=lambda: now[0])

    assert limiter.allow("client-a") is True
    assert limiter.allow("client-a") is True
    assert limiter.allow("client-a") is False
    assert limiter.allow("client-b") is True

    now[0] = 111.0
    assert limiter.allow("client-a") is True
