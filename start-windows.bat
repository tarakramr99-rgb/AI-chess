@echo off
rem Double-click to play on Windows. The game runs inside WSL, the Linux system that Windows can install.
cd /d "%~dp0"
wsl --status >nul 2>&1
if errorlevel 1 (
  echo Windows needs WSL first. Open PowerShell as administrator and run:  wsl --install
  echo Then restart the computer and open this file again.
  pause
  exit /b 1
)
wsl bash ./start-linux.sh --no-browser
pause
