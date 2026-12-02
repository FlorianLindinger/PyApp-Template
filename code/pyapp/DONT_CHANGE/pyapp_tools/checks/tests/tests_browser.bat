@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "browser" group of the launcher's tests (the browser terminal, including browser_terminal/tests); see DONT_CHANGE\tests\README.md and tests\src\groups.py.
call "%~dp0tests_all.bat" browser %*
exit /b %ERRORLEVEL%
