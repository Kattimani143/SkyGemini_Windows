@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo SkyGemini is not set up yet. Running SETUP_WINDOWS.bat first...
    call "%~dp0SETUP_WINDOWS.bat"
)
start "" ".venv\Scripts\pythonw.exe" "%~dp0main.py"
