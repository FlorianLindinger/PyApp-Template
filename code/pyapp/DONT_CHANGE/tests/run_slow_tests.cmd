@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "slow" group of the launcher's tests (dev tools with the real uv; downloads); see README.md and src\groups.py.
rem Without PYAPP_SLOW_TESTS=1 the group is skipped, so this launcher sets it.
set "PYAPP_SLOW_TESTS=1"
call "%~dp0run_launcher_tests.cmd" slow %*
exit /b %ERRORLEVEL%
