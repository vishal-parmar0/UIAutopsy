"""Headless Chromium automation package (Phase 4 runtime only)."""

from app.browser.run import (
    CHROMIUM_ARGS,
    NAVIGATION_TIMEOUT_MS,
    VIEWPORT,
    BrowserClosedError,
    BrowserError,
    BrowserManager,
    BrowserNavigationError,
    BrowserTimeoutError,
    BrowserUnavailableError,
    NavigationResult,
)

__all__ = [
    "CHROMIUM_ARGS",
    "NAVIGATION_TIMEOUT_MS",
    "VIEWPORT",
    "BrowserClosedError",
    "BrowserError",
    "BrowserManager",
    "BrowserNavigationError",
    "BrowserTimeoutError",
    "BrowserUnavailableError",
    "NavigationResult",
]
