@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\churro-document-studio.exe" (
  echo Run Install-Studio.ps1 first
  pause
  exit /b 1
)
start "" ".venv\Scripts\churro-document-studio.exe" %*
