@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0maintain\release.bat" %*
exit /b %ERRORLEVEL%
