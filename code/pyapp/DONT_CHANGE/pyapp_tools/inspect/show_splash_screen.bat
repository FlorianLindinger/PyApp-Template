:: Preview the splash with the current app name and icon; --seconds controls the duration.
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PYAPP_TOOL=preview_splash.py"
call "%~dp0..\src\_run_tool.bat" %*
exit /b %ERRORLEVEL%
