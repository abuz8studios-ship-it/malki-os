@echo off
REM ===========================================================
REM   MALKI OS - Build the Windows .exe installer
REM   Run this once. It produces dist-electron\Malki OS Setup-1.0.0.exe
REM ===========================================================
title Malki OS - Build Installer
cd /d "%~dp0"
color 0F

echo.
echo  ==========================================================
echo    MALKI OS - Building Windows installer
echo    This produces a real .exe like Slack or Discord.
echo  ==========================================================
echo.

REM 1. Activate venv
if not exist ".venv" (
  echo  [setup] Creating venv first...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -q -r backend\requirements.txt
pip install -q pyinstaller==6.10.0

REM 2. Install Node deps if missing
if not exist "node_modules" (
  echo  [setup] Installing node modules...
  call npm install
)

REM 3. Build React frontend
echo.
echo  [1/3] Building React frontend...
call npm run build
if errorlevel 1 (
  echo  ERROR: Frontend build failed.
  pause
  exit /b 1
)

REM 4. Bundle backend with PyInstaller
echo.
echo  [2/3] Bundling Python backend into single executable...
pyinstaller --noconfirm --onefile --name malki-backend ^
  --distpath build\bin ^
  --workpath build\pyi-work ^
  --hidden-import uvicorn.logging ^
  --hidden-import uvicorn.loops ^
  --hidden-import uvicorn.loops.auto ^
  --hidden-import uvicorn.protocols ^
  --hidden-import uvicorn.protocols.http ^
  --hidden-import uvicorn.protocols.http.auto ^
  --hidden-import uvicorn.protocols.websockets ^
  --hidden-import uvicorn.protocols.websockets.auto ^
  --hidden-import uvicorn.lifespan ^
  --hidden-import uvicorn.lifespan.on ^
  backend\main.py
if errorlevel 1 (
  echo  ERROR: PyInstaller failed.
  pause
  exit /b 1
)

REM 5. Package with electron-builder
echo.
echo  [3/3] Packaging the .exe installer with electron-builder...
call npx electron-builder --win
if errorlevel 1 (
  echo  ERROR: electron-builder failed.
  pause
  exit /b 1
)

echo.
echo  ==========================================================
echo    DONE. Bismillah.
echo.
echo    Your installer is at:
echo      dist-electron\Malki OS Setup-1.0.0.exe
echo.
echo    Share it. Install it on any Windows machine.
echo    No Python, no Node, no shell commands needed.
echo  ==========================================================
echo.
pause
