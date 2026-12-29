"""Environment configuration, constants, and strict Gemma 4 model allowlist."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Strict Gemma 4 allowlist — Gemini and other LLM providers are forbidden.
ALLOWED_GEMMA_MODELS: tuple[str, ...] = (
    "gemma-4-26b-a4b-it",
    "gemma-4-31b-it",
)
DEFAULT_GEMMA_MODEL: str = ALLOWED_GEMMA_MODELS[0]
DEFAULT_FRONTEND_ORIGIN: str = "http://localhost:3000"
DEFAULT_PORT: int = 8000

# CORS policy
CORS_ALLOW_METHODS: tuple[str, ...] = ("GET", "POST", "OPTIONS")
CORS_ALLOW_HEADERS: tuple[str, ...] = (
    "Content-Type",
    "X-Access-Password",
    "X-Access-Code",
    "X-User-Gemma-Key",
    "X-Gemma-Model",
)

# Request & upload limits (docs/API_SPECIFICATION.md, docs/SECURITY_ARCHITECTURE.md)
MAX_URL_LENGTH: int = 2048
MAX_REQUIREMENTS_LENGTH: int = 2000
MAX_NOTE_LENGTH: int = 2000
MAX_CHAT_MESSAGE_LENGTH: int = 2000
MAX_CHAT_REPLY_LENGTH: int = 4000
MAX_DESIGN_IMAGES: int = 5
MAX_EXTRA_IMAGES: int = 2
MAX_MODEL_IMAGES: int = 4
MAX_IMAGE_BYTES: int = 5 * 1024 * 1024
MAX_DESIGN_TOTAL_BYTES: int = 15 * 1024 * 1024
MAX_CODE_FILES: int = 3
MAX_CODE_FILE_BYTES: int = 100 * 1024
MAX_CONTROLS: int = 30
MAX_PAGE_SLICES: int = 3
MAX_SETUP_STEPS: int = 6

ALLOWED_SECTIONS: tuple[str, ...] = ("full", "top", "middle", "bottom")
ALLOWED_IMAGE_FORMATS: frozenset[str] = frozenset({"PNG", "JPEG"})
ALLOWED_CODE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".html",
        ".htm",
        ".css",
        ".scss",
        ".js",
        ".jsx",
        ".mjs",
        ".cjs",
        ".ts",
        ".tsx",
        ".json",
        ".py",
        ".vue",
        ".svelte",
        ".md",
        ".txt",
    }
)

# Lifecycle, rate limiting & timeouts
RUN_TTL_SECONDS: int = 3600
TTL_SWEEP_INTERVAL_SECONDS: int = 300
RATE_LIMIT_REQUESTS: int = 30
RATE_LIMIT_WINDOW_SECONDS: int = 60
READ_RATE_LIMIT_REQUESTS: int = max(RATE_LIMIT_REQUESTS * 8, 240)
AUDIT_TIMEOUT_SECONDS: int = 480
RETEST_TIMEOUT_SECONDS: int = 90
SETTLE_MAX_MS: int = 5000
REQUEST_TIMEOUT_MS: int = 20000
MODEL_IMAGE_MAX_WIDTH: int = 768
MODEL_IMAGE_QUALITY: int = 72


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
    """Parse comma-separated CORS origins, rejecting wildcards and stripping slashes."""
    source = raw if raw is not None and raw.strip() else DEFAULT_FRONTEND_ORIGIN
    origins: list[str] = []
    for item in source.split(","):
        cleaned = item.strip().rstrip("/")
        if not cleaned:
            continue
        if cleaned == "*":
            raise ValueError("FRONTEND_ORIGIN must not contain wildcard '*'.")
        origins.append(cleaned)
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
    rate_limit_requests: int = RATE_LIMIT_REQUESTS
    rate_limit_window_seconds: int = RATE_LIMIT_WINDOW_SECONDS
    run_ttl_seconds: int = RUN_TTL_SECONDS
    require_https_for_byok: bool = False

    def __post_init__(self) -> None:
        if self.gemma_model not in ALLOWED_GEMMA_MODELS:
            allowed = ", ".join(ALLOWED_GEMMA_MODELS)
            raise ValueError(
                f"Unsupported GEMMA_MODEL {self.gemma_model!r}. "
                f"Only Gemma 4 models are allowed: {allowed}."
            )
        if not (1 <= self.port <= 65535):
            raise ValueError(f"PORT must be between 1 and 65535, got {self.port}.")
        if self.rate_limit_requests < 1:
            raise ValueError("rate_limit_requests must be >= 1.")
        if self.rate_limit_window_seconds < 1:
            raise ValueError("rate_limit_window_seconds must be >= 1.")
        if self.run_ttl_seconds < 1:
            raise ValueError("run_ttl_seconds must be >= 1.")
        for origin in self.frontend_origins:
            if origin == "*":
                raise ValueError("frontend_origins must not contain wildcard '*'.")

    @property
    def read_rate_limit_requests(self) -> int:
        return max(self.rate_limit_requests * 8, 240)


def load_settings(*, load_env_file: bool = True) -> Settings:
    """Load validated settings from environment (and optional backend/.env)."""
    if load_env_file:
        env_path = Path(__file__).resolve().parent.parent / ".env"
        if env_path.is_file():
            load_dotenv(dotenv_path=env_path, override=False)

    # ACCESS_CODE takes precedence over the legacy ACCESS_PASSWORD alias.
    access_code = (os.getenv("ACCESS_CODE") or os.getenv("ACCESS_PASSWORD") or "").strip()
    allow_local = _parse_bool(os.getenv("ALLOW_LOCAL"), default=False)

    return Settings(
        gemini_api_key=(os.getenv("GEMINI_API_KEY") or "").strip(),
        gemma_model=(os.getenv("GEMMA_MODEL") or DEFAULT_GEMMA_MODEL).strip(),
        access_code=access_code,
        frontend_origins=parse_origins(os.getenv("FRONTEND_ORIGIN")),
        allow_local=allow_local,
        port=_parse_int(os.getenv("PORT"), default=DEFAULT_PORT),
        tmpdir=(os.getenv("TMPDIR") or tempfile.gettempdir()).strip(),
        trust_proxy_headers=_parse_bool(os.getenv("TRUST_PROXY_HEADERS"), default=False),
        require_https_for_byok=not allow_local,
    )
