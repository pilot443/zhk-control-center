@echo off
cd /d "%~dp0"
set "PY=pythonw"
if exist "..\_venv\Scripts\pythonw.exe" set "PY=..\_venv\Scripts\pythonw.exe"
start "" "%PY%" cabinet_app.py --demo
