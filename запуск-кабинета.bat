@echo off
cd /d "%~dp0"
if exist "..\_venv\Scripts\pythonw.exe" (
    start "" "..\_venv\Scripts\pythonw.exe" cabinet_app.py
) else (
    start "" pythonw cabinet_app.py
)
