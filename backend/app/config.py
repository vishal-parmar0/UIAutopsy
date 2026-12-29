from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ALLOWED_GEMMA_MODELS = ("gemma-4-26b-a4b-it", "gemma-4-31b-it")
DEFAULT_GEMMA_MODEL = "gemma-4-26b-a4b-it"

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB per image
MAX_DESIGN_IMAGES = 5
MAX_TOTAL_DESIGN_BYTES = 15 * 1024 * 1024  # 15 MB combined across section images
MAX_PAGE_SLICES = 3
MAX_CODE_FILE_BYTES = 100 * 1024  # 100 KB
MAX_FIX_CODE_FILES = 3
MAX_FIX_IMAGES = 2
ALLOWED_CODE_EXTENSIONS = frozenset({
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx",
    ".css", ".scss", ".html", ".htm", ".py",
    ".json", ".md", ".txt", ".vue", ".svelte",
})
MAX_REQUIREMENTS_CHARS = 2000
MAX_CONTROLS = 30
MAX_SETUP_STEPS = 6
AUDIT_TIMEOUT_SECONDS = 8 * 60  # 8 minutes
RUN_TTL_SECONDS = 60 * 60  # 1 hour
SETTLE_MAX_MS = 5000
RATE_LIMIT_REQUESTS = 30
RATE_LIMIT_WINDOW_SECONDS = 60
TEMP_DIR = Path(os.getenv("TMPDIR", "/tmp")) / "uiautopsy"


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = field(repr=False, default="")
    gemma_model: str = DEFAULT_GEMMA_MODEL
    access_password: str = field(repr=False, default="")
    frontend_origin: str = "http://localhost:3000"
    allow_local: bool = False
    port: int = 8000
    rate_limit_requests: int = RATE_LIMIT_REQUESTS
    rate_limit_window_seconds: int = RATE_LIMIT_WINDOW_SECONDS
    temp_dir: Path = TEMP_DIR

    def __post_init__(self) -> None:
        if self.gemma_model not in ALLOWED_GEMMA_MODELS:
            raise ValueError(
                f"Invalid GEMMA_MODEL '{self.gemma_model}'. "
                f"Only {', '.join(ALLOWED_GEMMA_MODELS)} are allowed."
            )


def load_settings() -> Settings:
    model = os.getenv("GEMMA_MODEL", DEFAULT_GEMMA_MODEL).strip() or DEFAULT_GEMMA_MODEL
    origins = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000").strip() or "http://localhost:3000"
    port_raw = os.getenv("PORT", "8000").strip()
    port = int(port_raw) if port_raw.isdigit() else 8000
    access_code = (os.getenv("ACCESS_CODE") or os.getenv("ACCESS_PASSWORD") or "").strip()
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemma_model=model,
        access_password=access_code,
        frontend_origin=origins,
        allow_local=_parse_bool(os.getenv("ALLOW_LOCAL"), default=False),
        port=port,
    )
