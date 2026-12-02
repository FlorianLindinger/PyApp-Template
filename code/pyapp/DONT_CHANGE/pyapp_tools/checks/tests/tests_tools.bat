@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "tools" group of the launcher's tests (the maintainer tools in pyapp_tools); see DONT_CHANGE\tests\README.md and tests\src\groups.py.
call "%~dp0tests_all.bat" tools %*
exit /b %ERRORLEVEL%
