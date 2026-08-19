# How to Run Malki OS — The Honest Manual

## Just want to use it? (One double-click)
1. Double-click **`START_MALKI.bat`** (Windows) or **`./START_MALKI.sh`** (Mac/Linux).
2. First run: it auto-installs Python deps (~30s) and Node modules (~2-3 min). One-time only.
3. Every run after: instant. The app opens.

**Prerequisites:** Python 3.11+, Node 20+. The launcher will tell you if either is missing and where to get it.

## Want a real .exe installer like Slack? (Build once, then double-click forever)
1. Double-click **`BUILD_INSTALLER.bat`**.
2. Wait ~5 minutes for the bundle.
3. Find `dist-electron\Malki OS Setup-1.0.0.exe` — that's your installer.
4. Double-click it. Install. Now Malki OS is in your Start menu like any other app.
5. Share the .exe with anyone — they don't need Python, Node, or a shell.

## What's running under the hood
- **Backend:** FastAPI on port 8900 (the agentic loop, agents, memory, all 18 endpoints)
- **Frontend:** Electron window pointing at React UI
- **Splash:** "Bismillah" splash while the backend boots
- **Health check:** Electron polls `/health` every 500ms until backend is ready

## Trouble?
- "Backend failed to start" → check that port 8900 is free. `netstat -ano | findstr :8900` to find what's using it.
- "Python not found" → install latest from python.org (3.13 fine).
- "Node not found" → install from nodejs.org (20+).
- Backend smoke test on its own: `cd malki-os && python -m backend.smoke_test` — if that passes, the core is fine.

Bismillah.

## Configuration
Copy `.env.example` to `.env` and add your keys. Optionally copy `data/config.example.json` to `data/config.json`.
