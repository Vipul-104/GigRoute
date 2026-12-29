@echo off
cd /d "%~dp0"
if not exist frontend\out\index.html (
  echo Build the frontend with run-web.ps1 first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m gigroute.interview
if errorlevel 1 pause
