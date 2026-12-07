@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0inspect\get_startup_time.bat" %*
exit /b %ERRORLEVEL%
