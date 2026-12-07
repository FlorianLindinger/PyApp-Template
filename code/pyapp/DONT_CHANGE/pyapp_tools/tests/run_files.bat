@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run the "files" group of the launcher's tests (static checks of the shipped files); see README.md and src\groups.py next to this file.
call "%~dp0run_all.bat" files %*
exit /b %ERRORLEVEL%
