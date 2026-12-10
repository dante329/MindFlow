@echo off
setlocal
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0build.ps1" run
if errorlevel 1 echo Startup failed. Check the message above and verify your JDK 21 installation.
pause
endlocal
