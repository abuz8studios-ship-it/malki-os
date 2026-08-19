@echo off
title Malki OS
color 0F
cd /d "%~dp0"

echo.
echo  ==========================================================
echo    MALKI OS - Booting
echo    Your sovereign mind. Your empire builder.
echo  ==========================================================
echo.

REM Sanity check: are we in the right folder?
if not exist "package.json" (
  echo  ERROR: This .bat is not in the malki-os folder.
  echo  Move it into: E:\ABU\COWORK_INSTRUCTIONS\malki-os\
  echo  Current folder: %CD%
  echo.
  pause
  exit /b 1
)

REM Python check
python --version >nul 2>&1
if errorlevel 1 (
  echo  ERROR: Python not found on PATH.
  echo  Install Python 3.10 or newer (3.13 latest) from https://www.python.org/downloads/
  echo  Make sure to check "Add Python to PATH" during install.
  echo.
  pause
  exit /b 1
)

REM Node check
node --version >nul 2>&1
if errorlevel 1 (
  echo  ERROR: Node.js not found on PATH.
  echo  Install Node 20+ from https://nodejs.org
  echo.
  pause
  exit /b 1
)

REM Detect first run
set FIRST_RUN=0
if not exist ".venv" set FIRST_RUN=1
if not exist "node_modules" set FIRST_RUN=1

if %FIRST_RUN%==1 (
  echo  [first-run] One-time setup. Takes 3-5 minutes total.
  echo.
)

REM 1. Python venv
if not exist ".venv" (
  echo  [1/4] Creating Python virtual environment...
  python -m venv .venv
  if errorlevel 1 (
    echo  ERROR: venv creation failed.
    echo.
    pause
    exit /b 1
  )
)

call .venv\Scripts\activate.bat

REM 2. Backend deps
echo  [2/4] Installing/checking Python dependencies...
pip install -q -r backend\requirements.txt
if errorlevel 1 (
  echo  ERROR: pip install failed. Check internet connection.
  echo.
  pause
  exit /b 1
)

REM 3. Node deps
if not exist "node_modules" (
  echo  [3/4] Installing Node modules ^(2-3 minutes^)...
  call npm install
  if errorlevel 1 (
    echo  ERROR: npm install failed.
    echo.
    pause
    exit /b 1
  )
) else (
  echo  [3/4] Node modules already installed.
)

REM 4. Launch
echo  [4/4] Launching Malki OS...
echo.
echo  Backend will start on http://localhost:8900
echo  An Electron window with the M logo will open shortly.
echo.
echo  ==========================================================
echo  Keep this window open while Malki OS is running.
echo  Closing this window also closes Malki OS.
echo  ==========================================================
echo.

call npm run dev

REM Keep window open after exit so user sees any error
echo.
echo  Malki OS exited. Press any key to close this window...
pause >nul
