@echo off
title Malki OS - Install Prerequisites
color 0F
cd /d "%~dp0"

echo.
echo  ==========================================================
echo    MALKI OS - One-shot prerequisite installer
echo    Uses winget (built into Windows 10+ and Windows 11)
echo  ==========================================================
echo.

REM 1. Check winget exists
where winget >nul 2>&1
if errorlevel 1 (
  echo  ERROR: winget not found on this machine.
  echo  winget ships with Windows 11 and recent Windows 10.
  echo  If you're on older Windows, install manually from:
  echo    Python: https://www.python.org/downloads/
  echo    Node:   https://nodejs.org/
  echo.
  pause
  exit /b 1
)

echo  [1/2] Installing Python 3.13 (latest)...
echo.
winget install --id Python.Python.3.13 --silent --accept-package-agreements --accept-source-agreements
if errorlevel 1 (
  echo  WARNING: Python install hit an issue. May already be installed.
  echo  Continuing...
)
echo.

echo  [2/2] Installing Node.js LTS (22.x)...
echo.
winget install --id OpenJS.NodeJS.LTS --silent --accept-package-agreements --accept-source-agreements
if errorlevel 1 (
  echo  WARNING: Node install hit an issue. May already be installed.
  echo  Continuing...
)
echo.

echo  ==========================================================
echo    DONE. Bismillah.
echo.
echo    NEXT STEPS:
echo    1. CLOSE this window
echo    2. CLOSE all other PowerShell / cmd windows
echo    3. Open a NEW PowerShell window (PATH refreshes only in new windows)
echo    4. Double-click START_MALKI.bat in this folder
echo  ==========================================================
echo.
pause
