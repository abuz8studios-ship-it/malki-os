@echo off
title Malki OS - Prerequisite Check
color 0F
cd /d "%~dp0"

echo.
echo  ==========================================================
echo    MALKI OS - System Check
echo  ==========================================================
echo.
echo   Folder: %CD%
echo.

REM 1. Python
echo  [Python]
python --version 2>nul
if errorlevel 1 (
  echo   X NOT INSTALLED. Download from: https://www.python.org/downloads/
  echo     Get Python 3.10 or newer (3.13 recommended). CHECK "Add Python to PATH" during install.
  set MISSING=1
) else (
  echo   OK Python found.
)
echo.

REM 2. Node
echo  [Node.js]
node --version 2>nul
if errorlevel 1 (
  echo   X NOT INSTALLED. Download from: https://nodejs.org
  echo     Get Node 20 LTS or newer.
  set MISSING=1
) else (
  echo   OK Node found.
)
echo.

REM 3. npm
echo  [npm]
npm --version 2>nul
if errorlevel 1 (
  echo   X NOT INSTALLED. It comes bundled with Node.js.
  set MISSING=1
) else (
  echo   OK npm found.
)
echo.

REM 4. Are we in the right folder?
echo  [Folder]
if exist "package.json" (
  if exist "backend\requirements.txt" (
    echo   OK This is the malki-os folder.
  ) else (
    echo   X package.json found but no backend folder.
    echo     This .bat must live in the malki-os folder.
    set MISSING=1
  )
) else (
  echo   X No package.json here.
  echo     This .bat must be in the malki-os folder.
  echo     Current folder: %CD%
  set MISSING=1
)
echo.

REM 5. Are deps installed?
echo  [Already installed?]
if exist ".venv" (echo   - Python venv: yes) else (echo   - Python venv: not yet)
if exist "node_modules" (echo   - Node modules: yes) else (echo   - Node modules: not yet)
echo.

echo  ==========================================================
if defined MISSING (
  echo    NOT READY. Fix the X items above, then run this again.
) else (
  echo    READY. Now double-click START_MALKI.bat to launch.
)
echo  ==========================================================
echo.
echo  Press any key to close this window...
pause >nul
