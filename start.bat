@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
set "START_FLAG="

if not "%2"=="" goto invalid_arguments
if "%1"=="" goto launch
if /I "%~1"=="--check-only" goto check_only
if /I "%~1"=="-CheckOnly" goto check_only
if /I "%~1"=="--no-browser" goto no_browser
if /I "%~1"=="-NoBrowser" goto no_browser
if /I "%~1"=="--help" goto help
goto invalid_arguments

:check_only
set "START_FLAG=-CheckOnly"
goto launch

:no_browser
set "START_FLAG=-NoBrowser"

:launch
set "START_ROOT=%~dp0"
if "%START_ROOT:~0,2%"=="\\" goto invalid_directory
pushd "%START_ROOT%" >nul 2>nul || goto invalid_directory

"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" ^
    -NoLogo -NoProfile ^
    -File "%START_ROOT%scripts\bootstrap.ps1" %START_FLAG%

set "START_EXIT=%ERRORLEVEL%"
popd
exit /b %START_EXIT%

:help
echo Usage: start.bat [--check-only ^| --no-browser ^| --help]
echo   --check-only   Verify the existing local runtime without changes.
echo   --no-browser   Start the application without opening the browser.
echo   -CheckOnly and -NoBrowser remain supported.
exit /b 0

:invalid_arguments
echo Usage: start.bat [--check-only ^| --no-browser ^| --help] 1>&2
exit /b 2

:invalid_directory
echo UpdatePilot AI: local project directory could not be opened. 1>&2
exit /b 1
