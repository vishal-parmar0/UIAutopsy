# Diagram 03 — Website Scanning Workflow

Covers both `POST /scan` (synchronous) and `POST /scans` (async polled job used by the frontend). Both delegate to `_perform_scan()` in `backend/app/main.py`.

```mermaid
flowchart TD
    A["Receive scan request: url, 1-5 images, requirements, section, batch_offset"] --> B["Rate limit + Auth check (X-User-Gemma-Key or X-Access-Code/Password)"]
    B --> C["Validate requirements <= 2000 chars, section in full/top/middle/bottom"]
    C --> D["validate_url(): http/https only, no creds, block metadata/private/CGNAT IPs"]
    D -->|Blocked| E["400 bad_url"]
    D -->|Allowed| F["Read & validate 1-5 PNG/JPEG images (max 5 MB each, 15 MB total)"]
    F -->|Invalid or oversize| G["400/413/422 error"]
    F -->|Valid| H["BrowserManager.scan_page()"]
    H --> I["Capture viewport slices (max 3: Top/Middle/Bottom) + collect up to 30 controls"]
    I --> J{"batch_offset >= total_available?"}
    J -->|Yes| K["Wrap batch_offset to 0 + add warning"]
    J -->|No| L["Use requested batch_offset"]
    K --> M["GemmaClient.understand() with design images + page slices + controls"]
    L --> M
    M --> N{"design_matches_page == false with high/medium confidence?"}
    N -->|Yes| O["Raise DesignMismatchError: delete temp files, skip saving overlays"]
    O --> P["/scan: 422 design_mismatch | /scans: state=failed"]
    N -->|No| Q{"Gemma 4 unavailable or parse failed after 1 repair?"}
    Q -->|Invalid key| R["401 invalid_key (no fallback)"]
    Q -->|503/504/429 or parse fail| S["build_fallback_plan() for controls + warning"]
    Q -->|Success| T["Validated plans + missing items list"]
    S --> U["Draw numbered control outlines + save PNGs + save ScanRecord"]
    T --> U
    U --> V["Return ScanResponse (scan_id, screenshot_image, slice_images, controls, plans, missing)"]
```
