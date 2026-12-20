@echo off
cd /d "%~dp0"
if exist "Vicehub.exe" (
    start "" "%~dp0Vicehub.exe"
    exit /b
)
python server.py
if errorlevel 1 pause
