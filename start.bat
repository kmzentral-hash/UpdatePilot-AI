@echo off
setlocal
title STUDIO M360 - UpdatePilot AI

cd /d "%~dp0"

"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" ^
    -NoLogo -NoProfile ^
    -File "%~dp0scripts\bootstrap.ps1" %*

set "EXITCODE=%ERRORLEVEL%"

if not "%EXITCODE%"=="0" (
    echo.
    echo UpdatePilot AI could not start.
    pause
)

exit /b %EXITCODE%
