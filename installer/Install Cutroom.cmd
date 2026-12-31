@echo off
setlocal
title Cutroom Studio setup
cd /d "%~dp0"
if not exist "files\setup.py" goto extract
if not exist "files\runtime\python.exe" goto extract
"files\runtime\python.exe" -E -B -X utf8 "files\setup.py"
echo.
pause
exit /b
:extract
echo Please extract the ZIP first: right-click it, choose Extract All,
echo then open Install Cutroom from the extracted folder.
echo.
pause
