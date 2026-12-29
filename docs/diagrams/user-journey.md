# Diagram 06 — User Journey

End-to-end user journey across the three Next.js routes (`/`, `/sample`, and `/audit`).

```mermaid
flowchart LR
    Landing["Landing Page (/)"]
    Sample["Offline Sample Report (/sample)"]
    Setup["Audit Workspace: Setup Canvas (/audit - new)"]
    Auth["AccessModal (Access Code or BYOK Gemma Key)"]
    ScanProg["Scanning Progress (polls GET /scans/{id})"]
    Review["Review & Select Controls (canvas cards + DetailPanel)"]
    AuditProg["Running Audit Progress (polls GET /audits/{id})"]
    Report["Results & Proof Canvas (Works / Broken / Unclear / Not found)"]
    Retest["Edit Purpose / Expected / Setup Steps -> Re-audit"]
    Assist["Fix Plan Drawer & Gemma 4 Chat Dock"]
    Export["Export JSON / Text HTML / Copy Fix Prompt"]
    History["Session History Drawer (localStorage, 1h TTL)"]

    Landing -->|"View sample report"| Sample
    Landing -->|"Start audit"| Setup
    Setup -->|"Click Start scan"| Auth
    Auth -->|"Credentials kept in RAM"| ScanProg
    ScanProg -->|"Success (no design mismatch)"| Review
    ScanProg -->|"Design mismatch or error"| Setup
    Review -->|"Select controls & click Start audit"| AuditProg
    AuditProg -->|"Done or Cancelled"| Report
    Report --> Retest
    Retest --> Report
    Report --> Assist
    Report --> Export
    Report --> History
    History -->|"Restore snapshot"| Report
```
