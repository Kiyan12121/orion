@echo off
setlocal EnableDelayedExpansion
title ORION Box launcher
cd /d "%~dp0"

rem --- find a console Python (python.exe, so the box can show its status) ---
set "PY="
if exist python_path.txt (
  set /p PYW=<python_path.txt
  if defined PYW set "PY=!PYW:pythonw.exe=python.exe!"
)
if defined PY if not exist "!PY!" set "PY="
if not defined PY for %%V in (314 313 312 311 310) do (
  if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
)
if not defined PY for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%P"
if not defined PY (
  echo Python not found - run 1_SETUP.bat first.
  pause
  exit /b
)

echo.
echo  Starting ORION in BOX MODE (always-on). It auto-restarts if it ever stops.
echo  Your phone connects to this laptop over Tailscale while it is running.
echo  Leave it running when you are out; CLOSE THIS WINDOW to stop it for good.
echo.
:loop
"%PY%" "%~dp0ORION.pyw" --box
echo.
echo  [%date% %time%] ORION box stopped (exit %errorlevel%). Restarting in 5s - close this window to stop.
timeout /t 5 /nobreak >nul
goto loop
