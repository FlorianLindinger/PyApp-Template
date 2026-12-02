:: Runs check_repository.py with the launcher's Python (the one the template itself resolved).
:: Arguments are passed on; see the docstring of check_repository.py.
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PYAPP_TOOL=check_repository.py"
call "%~dp0..\..\src\_run_tool.bat" %*
exit /b %ERRORLEVEL%
