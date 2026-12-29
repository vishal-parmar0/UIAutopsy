# TaskBoard Demo (Standalone Test Target)

Standalone static web application used as a deterministic target for auditing UIAutopsy. It is intentionally separated from `frontend/` so it can be served independently over HTTP.

## Contents

- `index.html` — Demo landing page linking to the broken and fixed versions.
- `broken/index.html` — TaskBoard with **4 intentionally planted bugs**.
- `fixed/index.html` — Visually equivalent TaskBoard where **all controls work**.
- `design.png` — **Pending Phase 2 visual assets** (no placeholder image created in Phase 1).

## Four Planted Bugs (`broken/index.html`)

| # | Control | Broken Behavior | Fixed Behavior |
|---|---|---|---|
| 1 | **Toggle dark mode** | Click handler is a no-op; theme never changes. | Toggles `data-theme` between `light` and `dark`. |
| 2 | **Search** | Submitting/clicking Search does not filter tasks. | Filters visible tasks case-insensitively by title and updates status text. |
| 3 | **Clear completed** | Click handler is a no-op; completed tasks remain. | Removes all completed tasks and updates summary counts. |
| 4 | **Add task** | Submitting/clicking Add task does not add a task. | Adds the new task to the list (or shows inline validation when empty). |

Working in **both** versions:
- **About** button opens/closes the TaskBoard modal (`Escape` also closes it).
- Task completion checkboxes toggle open/completed state and update counts.
- Per-task **Delete** buttons (including `Delete Review design mockup`) delete the targeted task.

## Running Locally

```bash
cd demo
python3 -m http.server 4000 --bind 127.0.0.1
```

Open:
- Demo index: `http://127.0.0.1:4000/`
- Broken version: `http://127.0.0.1:4000/broken/index.html`
- Fixed version: `http://127.0.0.1:4000/fixed/index.html`

> When auditing localhost targets in later phases, set `ALLOW_LOCAL=true` in `backend/.env` for local development only (keep `ALLOW_LOCAL=false` in production).
