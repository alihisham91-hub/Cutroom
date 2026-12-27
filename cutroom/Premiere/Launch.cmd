@echo off
setlocal
cd /d "%LOCALAPPDATA%\Cutroom" || exit /b 1
start "" ".runtime\Scripts\pythonw.exe" -E -s background.py
