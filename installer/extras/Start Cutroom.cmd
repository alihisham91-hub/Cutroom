@echo off
setlocal
cd /d "%~dp0"
set "PATH=%CD%\tools;C:\ffmpeg\bin;C:\ffmpeg;%ProgramFiles%\Tesseract-OCR;%PATH%;%CD%\remotion\node_modules\@remotion\compositor-win32-x64-msvc"
runtime\python.exe -E -B -X utf8 keeper.py
if errorlevel 1 pause
