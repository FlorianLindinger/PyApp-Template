@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "git" group of the launcher's tests (the Git hooks and their checks); see DONT_CHANGE\tests\README.md and tests\src\groups.py.
call "%~dp0tests_all.bat" git %*
exit /b %ERRORLEVEL%
