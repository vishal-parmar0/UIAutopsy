from __future__ import annotations

import socket
from unittest.mock import patch

import pytest

from app.config import ALLOWED_GEMMA_MODELS, Settings
from app.security import (
    RateLimiter,
    URLBlockedError,
    check_access_password,
    is_safe_image_name,
    validate_url,
)


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "ftp://example.com/file",
        "http://user:pass@example.com",
        "http://127.0.0.1:8000",
        "http://localhost:3000",
        "http://[::1]:8000",
        "http://10.0.0.1",
        "http://172.16.5.1",
        "http://192.168.1.1",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://[fd00:ec2::254]/latest/meta-data/",
        "http://100.64.0.1",
        "http://0.0.0.0",
        "http://224.0.0.1",
        "http://[::ffff:127.0.0.1]/",
        "http://[::ffff:169.254.169.254]/",
    ],
)
def test_validate_url_blocks_unsafe_targets(bad_url: str) -> None:
    with pytest.raises(URLBlockedError):
        validate_url(bad_url, allow_local=False)


def test_validate_url_allows_localhost_only_when_flag_enabled() -> None:
    assert validate_url("http://localhost:3000/app", allow_local=True).startswith("http://localhost:3000")
    assert validate_url("http://127.0.0.1:8080/", allow_local=True).startswith("http://127.0.0.1:8080")
    # Cloud metadata must stay blocked even with ALLOW_LOCAL=true.
    with pytest.raises(URLBlockedError):
        validate_url("http://169.254.169.254/latest/meta-data/", allow_local=True)
    with pytest.raises(URLBlockedError):
        validate_url("http://10.0.0.5/", allow_local=True)


def test_validate_url_blocks_hostname_resolving_to_private_ip() -> None:
    fake_info = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.25", 80))]
    with patch("app.security.socket.getaddrinfo", return_value=fake_info):
        with pytest.raises(URLBlockedError):
            validate_url("https://evil.example.com", allow_local=False)


def test_validate_url_allows_public_resolved_ip() -> None:
    fake_info = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
    with patch("app.security.socket.getaddrinfo", return_value=fake_info):
        assert validate_url("https://example.com", allow_local=False) == "https://example.com"


def test_access_password_constant_time() -> None:
    assert check_access_password("secret123", "secret123") is True
    assert check_access_password("secret124", "secret123") is False
    assert check_access_password(None, "secret123") is False
    assert check_access_password("secret123", "") is False


def test_safe_image_name_blocks_path_traversal() -> None:
    assert is_safe_image_name("0123456789abcdef0123456789abcdef.png") is True
    assert is_safe_image_name("../secret.png") is False
    assert is_safe_image_name("0123456789abcdef.exe") is False
    assert is_safe_image_name("sub/0123456789abcdef.png") is False


def test_rate_limiter_enforces_limit() -> None:
    limiter = RateLimiter(max_requests=2, window_seconds=60)
    assert limiter.allow("1.2.3.4") is True
    assert limiter.allow("1.2.3.4") is True
    assert limiter.allow("1.2.3.4") is False
    assert limiter.allow("5.6.7.8") is True


def test_settings_rejects_non_gemma4_models() -> None:
    for allowed in ALLOWED_GEMMA_MODELS:
        s = Settings(gemma_model=allowed)
        assert s.gemma_model == allowed
    with pytest.raises(ValueError):
        Settings(gemma_model="gemini-2.5-flash")
    with pytest.raises(ValueError):
        Settings(gemma_model="gemma-3-27b-it")
