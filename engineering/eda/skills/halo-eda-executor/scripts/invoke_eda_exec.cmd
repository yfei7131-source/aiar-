@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0invoke_eda_exec.ps1" %*
exit /b %ERRORLEVEL%
