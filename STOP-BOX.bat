@echo off
title Stop ORION Box
rem Stops the headless ORION box started by START-BOX.bat (matches its window title).
taskkill /FI "WINDOWTITLE eq ORION Box*" /T /F >nul 2>nul
if %errorlevel%==0 (
  echo ORION box stopped.
) else (
  echo No running ORION box found.
)
timeout /t 2 >nul
exit /b
