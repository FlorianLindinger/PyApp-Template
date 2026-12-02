@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "app" group of the launcher's tests (starting and ending an app); see DONT_CHANGE\tests\README.md and tests\src\groups.py.
call "%~dp0tests_all.bat" app %*
exit /b %ERRORLEVEL%
