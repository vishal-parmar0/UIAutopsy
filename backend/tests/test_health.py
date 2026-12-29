"""Phase 1 tests for configuration validation and GET /health."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import ALLOWED_GEMMA_MODELS, Settings, load_settings, parse_origins
from app.main import create_app


def test_health_default_response(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "browser_ready": False,
        "screenshot_ok": None,
        "gemma_model": "gemma-4-26b-a4b-it",
        "gemma_configured": False,
        "code_enabled": False,
        "allow_local": False,
        "busy": False,
    }


def test_health_reflects_configured_settings() -> None:
    settings = Settings(
        gemini_api_key="test-key-value-not-real",
        gemma_model="gemma-4-31b-it",
        access_code="test-code-not-real",
        allow_local=True,
    )
    app = create_app(settings=settings)
    with TestClient(app) as test_client:
        response = test_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "browser_ready": False,
        "screenshot_ok": None,
        "gemma_model": "gemma-4-31b-it",
        "gemma_configured": True,
        "code_enabled": True,
        "allow_local": True,
        "busy": False,
    }


@pytest.mark.parametrize("model", ALLOWED_GEMMA_MODELS)
def test_settings_accepts_allowed_gemma4_models(model: str) -> None:
    settings = Settings(gemma_model=model)
    assert settings.gemma_model == model


@pytest.mark.parametrize("invalid_model", ["gemini-2.5-flash", "gemini-2.0-pro", "gpt-4o", ""])
def test_settings_rejects_non_gemma4_models(invalid_model: str) -> None:
    with pytest.raises(ValueError, match="Only Gemma 4 models are allowed"):
        Settings(gemma_model=invalid_model)


def test_settings_repr_hides_secrets() -> None:
    settings = Settings(
        gemini_api_key="super-secret-api-key",
        access_code="super-secret-access-code",
    )
    rendered = repr(settings)
    assert "super-secret-api-key" not in rendered
    assert "super-secret-access-code" not in rendered


def test_access_code_takes_precedence_over_legacy_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ACCESS_CODE", "primary-code")
    monkeypatch.setenv("ACCESS_PASSWORD", "legacy-password")
    settings = load_settings(load_env_file=False)
    assert settings.access_code == "primary-code"

    monkeypatch.delenv("ACCESS_CODE")
    fallback_settings = load_settings(load_env_file=False)
    assert fallback_settings.access_code == "legacy-password"


def test_load_settings_defaults_and_origin_normalization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in (
        "GEMINI_API_KEY",
        "GEMMA_MODEL",
        "ACCESS_CODE",
        "ACCESS_PASSWORD",
        "FRONTEND_ORIGIN",
        "ALLOW_LOCAL",
        "PORT",
        "TRUST_PROXY_HEADERS",
    ):
        monkeypatch.delenv(var, raising=False)

    settings = load_settings(load_env_file=False)
    assert settings.allow_local is False
    assert settings.trust_proxy_headers is False
    assert settings.port == 8000
    assert settings.frontend_origins == ("http://localhost:3000",)
    assert parse_origins("https://app.example.com/, http://localhost:3000/ ") == (
        "https://app.example.com",
        "http://localhost:3000",
    )
