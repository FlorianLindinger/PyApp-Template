@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0inspect\get_longest_paths.bat" %*
exit /b %ERRORLEVEL%
