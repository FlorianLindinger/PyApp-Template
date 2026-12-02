@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run all launcher regression tests (DONT_CHANGE\tests\src); optional groups or file patterns,
rem e.g. browser or test_wrapper.py.
set "PYAPP_ENTRY_SCRIPT=%~dp0..\..\..\scripts\dev_tools\main.py"
call "%~dp0..\..\..\scripts\bootstrap\run.bat" test %*
exit /b %ERRORLEVEL%
