@echo off
REM ─── collab-bridge launcher ─────────────────────────────────────────────────
REM This script sets things up and launches the dashboard with one double-click.

cd /d "%~dp0"

echo Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.11+ from https://python.org
    pause
    exit /b 1
)

echo Installing / updating dependencies...
python -m pip install -q -r requirements.txt

echo.
echo Starting Collab Bridge Dashboard...
echo   Make sure Collaborator is open and LM Studio has a model loaded.
echo.

python app.py

pause
