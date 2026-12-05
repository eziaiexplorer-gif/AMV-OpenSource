@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0INSTALL-AMV.ps1" %*
set "AMV_EXIT=%ERRORLEVEL%"
if "%AMV_EXIT%"=="0" exit /b 0
echo AMV gagal. Exit code %AMV_EXIT%.
pause
exit /b %AMV_EXIT%
