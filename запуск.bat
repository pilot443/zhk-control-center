@echo off
cd /d "%~dp0"
start "" pythonw center_app.py
timeout /t 2 /nobreak >nul
start "" pythonw emulator_app.py
