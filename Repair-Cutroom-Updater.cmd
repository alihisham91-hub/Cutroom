@echo off
setlocal
title Cutroom updater repair
set "ROOT=%LOCALAPPDATA%\Cutroom"
set "PY=%ROOT%\.runtime\Scripts\python.exe"
set "SCRIPT=%TEMP%\cutroom-updater-repair.py"
if not exist "%PY%" (
  echo Cutroom bundled Python was not found.
  echo Expected: %PY%
  pause
  exit /b 1
)
where curl.exe >nul 2>nul
if errorlevel 1 (
  echo Windows curl.exe is required for this one-time repair.
  pause
  exit /b 1
)
echo Downloading the pinned Cutroom updater repair...
curl.exe --fail --location --silent --show-error "https://raw.githubusercontent.com/alihisham91-hub/Cutroom/d5636ecf3edba9aa55fad03d18125f2a02d13d60/updater_repair.py" --output "%SCRIPT%"
if errorlevel 1 (
  echo Download failed. No Cutroom files were changed.
  pause
  exit /b 1
)
"%PY%" -I -S -B "%SCRIPT%"
set "RESULT=%ERRORLEVEL%"
del "%SCRIPT%" >nul 2>nul
echo.
if not "%RESULT%"=="0" echo Repair did not complete. See the message above.
pause
exit /b %RESULT%
