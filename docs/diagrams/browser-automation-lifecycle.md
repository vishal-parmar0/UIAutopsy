# Diagram 04 — Browser Automation Lifecycle

Lifecycle of the singleton headless Chromium instance (`BrowserManager` in `backend/app/browser/run.py`) and per-action isolated `BrowserContext` used during `scan_page()` and `test_control_once()`.

```mermaid
stateDiagram-v2
    [*] --> Stopped
    Stopped --> Starting : FastAPI lifespan start() or lazy start()
    Starting --> Ready : Chromium launched (headless, 1 worker)

    state Ready {
        [*] --> Idle
        Idle --> NewContext : _new_safe_context()
        NewContext --> Routed : Install route("**/*") SSRF guard + block service workers
        Routed --> Navigating : page.goto(domcontentloaded, 25s) + _wait_settle()
        Navigating --> ScanPath : scan_page()
        Navigating --> ControlPath : test_control_once()

        state ScanPath {
            MeasureHeight --> CaptureSlices : Scroll Top/Middle/Bottom (max 3)
            CaptureSlices --> CollectDOM : COLLECT_CONTROLS_JS (visible interactive elements)
            CollectDOM --> BatchSlice : Apply section & batch_offset (max 30)
        }

        state ControlPath {
            ExternalCheck --> SetupSteps : Optional 0-6 setup steps
            SetupSteps --> IdleNoise : Capture state twice (450ms apart)
            IdleNoise --> BeforeShot : Screenshot + draw #id outline
            BeforeShot --> Act : Click (or fill + Enter for textbox/searchbox)
            Act --> Settle : _wait_settle(max 5000ms)
            Settle --> AfterShot : Screenshot + draw #id outline + compute_state_diff()
        }

        ScanPath --> ClosingContext : finally context.close()
        ControlPath --> ClosingContext : finally context.close()
        ClosingContext --> Idle
    }

    Ready --> Stopped : FastAPI lifespan stop()
    Stopped --> [*]
```
