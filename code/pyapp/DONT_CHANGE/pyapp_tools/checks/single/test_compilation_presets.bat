:: Runs test_compilation_presets.py with the launcher's Python (the one the template itself resolved).
:: Arguments are passed on; see the docstring of test_compilation_presets.py.
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PYAPP_TOOL=test_compilation_presets.py"
call "%~dp0..\..\src\_run_tool.bat" %*
exit /b %ERRORLEVEL%
