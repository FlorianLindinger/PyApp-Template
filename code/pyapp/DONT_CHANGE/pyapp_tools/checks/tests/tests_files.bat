@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "files" group of the launcher's tests (static checks of the shipped files); see DONT_CHANGE\tests\README.md and tests\src\groups.py.
call "%~dp0tests_all.bat" files %*
exit /b %ERRORLEVEL%
