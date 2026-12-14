@echo off
setlocal DisableDelayedExpansion
title Churro Document Studio - Update
pushd "%~dp0" || (echo Cannot open Studio folder. & pause & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
    echo Studio is not installed here. Run Install-Studio.ps1 first.
    popd
    pause
    exit /b 1
)
rem CMD reads this entire block before the updater can replace this file.
(
    ".venv\Scripts\python.exe" -I -B "scripts\update.py"
    if errorlevel 1 (
        popd
        pause
        exit /b 1
    )
    popd
    pause
    exit /b 0
)
