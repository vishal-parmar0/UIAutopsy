"""Environment configuration and strict model allowlist for UIAutopsy."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ALLOWED_GEMMA_MODELS: tuple[str, ...] = (
    "gemma-4-26b-a4b-it",
    "gemma-4-31b-it",
)
DEFAULT_GEMMA_MODEL: str = ALLOWED_GEMMA_MODELS[0]
DEFAULT_FRONTEND_ORIGIN: str = "http://localhost:3000"
DEFAULT_PORT: int = 8000


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(raw: str | None, default: int) -> int:
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Expected integer environment value, got {raw!r}") from exc


def parse_origins(raw: str | None) -> tuple[str, ...]:
    """Parse comma-separated CORS origins and strip trailing slashes."""
    source = raw if raw is not None and raw.strip() else DEFAULT_FRONTEND_ORIGIN
    origins = [item.strip().rstrip("/") for item in source.split(",") if item.strip()]
    return tuple(origins) if origins else (DEFAULT_FRONTEND_ORIGIN,)


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings loaded from environment variables."""

    gemini_api_key: str = field(default="", repr=False)
    gemma_model: str = DEFAULT_GEMMA_MODEL
    access_code: str = field(default="", repr=False)
    frontend_origins: tuple[str, ...] = (DEFAULT_FRONTEND_ORIGIN,)
    allow_local: bool = False
    port: int = DEFAULT_PORT
    tmpdir: str = field(default_factory=tempfile.gettempdir)
    trust_proxy_headers: bool = False

    def __post_init__(self) -> None:
        if self.gemma_model not in ALLOWED_GEMMA_MODELS:
            allowed = ", ".join(ALLOWED_GEMMA_MODELS)
            raise ValueError(
                f"Unsupported GEMMA_MODEL {self.gemma_model!r}. "
                f"Only Gemma 4 models are allowed: {allowed}."
            )
        if not (1 <= self.port <= 65535):
            raise ValueError(f"PORT must be between 1 and 65535, got {self.port}.")


def load_settings(*, load_env_file: bool = True) -> Settings:
    """Load validated settings from environment (and optional backend/.env)."""
    if load_env_file:
        env_path = Path(__file__).resolve().parent.parent / ".env"
        if env_path.is_file():
            load_dotenv(dotenv_path=env_path, override=False)

    # ACCESS_CODE takes precedence over the legacy ACCESS_PASSWORD alias.
    access_code = (os.getenv("ACCESS_CODE") or os.getenv("ACCESS_PASSWORD") or "").strip()

    return Settings(
        gemini_api_key=(os.getenv("GEMINI_API_KEY") or "").strip(),
        gemma_model=(os.getenv("GEMMA_MODEL") or DEFAULT_GEMMA_MODEL).strip(),
        access_code=access_code,
        frontend_origins=parse_origins(os.getenv("FRONTEND_ORIGIN")),
        allow_local=_parse_bool(os.getenv("ALLOW_LOCAL"), default=False),
        port=_parse_int(os.getenv("PORT"), default=DEFAULT_PORT),
        tmpdir=(os.getenv("TMPDIR") or tempfile.gettempdir()).strip(),
        trust_proxy_headers=_parse_bool(os.getenv("TRUST_PROXY_HEADERS"), default=False),
    )
