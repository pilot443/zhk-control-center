@echo off
cd /d "%~dp0"
set PY=pythonw
if exist "..\_venv\Scripts\pythonw.exe" set PY=..\_venv\Scripts\pythonw.exe
start "" %PY% center_app.py
timeout /t 2 /nobreak >nul
start "" %PY% emulator_app.py
