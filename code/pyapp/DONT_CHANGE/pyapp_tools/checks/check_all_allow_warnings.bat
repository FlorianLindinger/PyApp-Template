:: Run check_all with Pyrefly warnings allowed. Errors still fail.
@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0check_all.bat" --allow-warnings %*
exit /b %ERRORLEVEL%
