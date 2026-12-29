# Diagram 10 — Major Component Relationships

Code-level dependency map between frontend modules and backend Python packages.

```mermaid
flowchart LR
    subgraph Frontend["frontend/"]
        LP["app/page.tsx (Landing)"]
        SP["app/sample/page.tsx (Offline Sample)"]
        AP["app/audit/page.tsx (2,641-line Workspace Orchestrator)"]
        API_TS["lib/api.ts"]
        TYPES["lib/types.ts"]
        EXP["lib/ReportExport.ts"]
        SJSON["lib/sampleReport.json"]

        NAV["WorkspaceTopNav.tsx"]
        SIDE["WorkspaceSidebar.tsx"]
        SETUP["AuditSetupNodes.tsx"]
        CARD["ControlCardNode.tsx"]
        DETAIL["DetailPanel.tsx"]
        DOCK["BottomInputBar.tsx"]
        CTRLS["CanvasControls.tsx"]
        DOTS["DotGridLayer.tsx"]
        MODAL["AccessModal.tsx"]
        AIMG["AuthImage.tsx"]
        THEME["ThemeToggle.tsx"]
        MOTION["LandingMotion.tsx"]

        LP --> MOTION
        LP --> THEME
        SP --> SJSON
        SP --> THEME
        AP --> API_TS
        AP --> TYPES
        AP --> EXP
        AP --> NAV
        AP --> SIDE
        AP --> SETUP
        AP --> CARD
        AP --> DETAIL
        AP --> DOCK
        AP --> CTRLS
        AP --> DOTS
        AP --> MODAL
        SETUP --> AIMG
        CARD --> AIMG
        DETAIL --> AIMG
        NAV --> THEME
    end

    subgraph Backend["backend/app/"]
        MAIN["main.py"]
        CFG["config.py"]
        MOD["models.py"]
        SEC["security.py"]
        STR["store.py"]
        BR_RUN["browser/run.py"]
        BR_COL["browser/collect.py"]
        BR_ST["browser/state.py"]
        GC["gemma/client.py"]
        GP["gemma/prompts.py"]
        GPa["gemma/parse.py"]
        JR["judge/rules.py"]
        JV["judge/verdict.py"]

        MAIN --> CFG
        MAIN --> MOD
        MAIN --> SEC
        MAIN --> STR
        MAIN --> BR_RUN
        MAIN --> GC
        MAIN --> JR
        MAIN --> JV
        BR_RUN --> BR_COL
        BR_RUN --> BR_ST
        BR_RUN --> SEC
        GC --> GP
        GC --> GPa
        STR --> SEC
    end

    API_TS -->|"HTTP / JSON / Multipart"| MAIN
```
