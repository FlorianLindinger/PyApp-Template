@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "slow" group of the launcher's tests (dev tools with the real uv; downloads); see DONT_CHANGE\tests\README.md and tests\src\groups.py.
rem Without PYAPP_SLOW_TESTS=1 the group is skipped, so this launcher sets it.
set "PYAPP_SLOW_TESTS=1"
call "%~dp0tests_all.bat" slow %*
exit /b %ERRORLEVEL%
