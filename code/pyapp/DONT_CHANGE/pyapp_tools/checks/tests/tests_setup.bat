@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "setup" group of the launcher's tests (settings, environment, uv and Python); see DONT_CHANGE\tests\README.md and tests\src\groups.py.
call "%~dp0tests_all.bat" setup %*
exit /b %ERRORLEVEL%
