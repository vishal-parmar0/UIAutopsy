"""Headless Chromium automation and element discovery package (Phases 4–5)."""

from app.browser.collect import (
    COLLECT_CONTROLS_JS,
    SUPPORTED_ARIA_ROLES,
    CapturedSlice,
    CollectedBatch,
    PageScanResult,
    compute_slice_offsets,
    parse_collected_controls,
)
from app.browser.run import (
    CHROMIUM_ARGS,
    NAVIGATION_TIMEOUT_MS,
    SCAN_SETTLE_MAX_MS,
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
    "COLLECT_CONTROLS_JS",
    "NAVIGATION_TIMEOUT_MS",
    "SCAN_SETTLE_MAX_MS",
    "SUPPORTED_ARIA_ROLES",
    "VIEWPORT",
    "BrowserClosedError",
    "BrowserError",
    "BrowserManager",
    "BrowserNavigationError",
    "BrowserTimeoutError",
    "BrowserUnavailableError",
    "CapturedSlice",
    "CollectedBatch",
    "NavigationResult",
    "PageScanResult",
    "compute_slice_offsets",
    "parse_collected_controls",
]
