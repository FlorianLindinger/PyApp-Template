@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0checks\check_all.bat" %*
exit /b %ERRORLEVEL%
