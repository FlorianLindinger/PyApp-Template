@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "browser" group of the launcher's tests (the browser terminal, including browser_terminal/tests); see README.md and src\groups.py next to this file.
call "%~dp0run_all.bat" browser %*
exit /b %ERRORLEVEL%
