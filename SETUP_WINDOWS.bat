@echo off
setlocal
title SkyGemini Windows Setup
cd /d "%~dp0"

echo ==================================================
echo   SkyGemini - Windows AI Desktop Agent Setup
echo ==================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed!
    echo Download Python 3.11+ from https://www.python.org/downloads/
    echo IMPORTANT: Check "Add python.exe to PATH" during install.
    pause
    exit /b 1
)

python --version
echo.

if not exist ".venv" (
    echo [1/3] Creating virtual environment (.venv)...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create .venv
        pause
        exit /b 1
    )
) else (
    echo [1/3] Existing .venv found.
)

echo [2/3] Upgrading pip and installing dependencies...
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Package installation failed. Check your internet connection.
    pause
    exit /b 1
)

echo [3/3] Creating Desktop shortcut (SkyGemini.lnk)...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s = (New-Object -COM WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop') + '\SkyGemini.lnk');" ^
  "$s.TargetPath = '%~dp0START_SKYGEMINI.bat';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.Description = 'SkyGemini - Gemini AI Desktop Agent';" ^
  "$s.Save()"

echo.
echo ==================================================
echo   SETUP COMPLETE!
echo   Double-click START_SKYGEMINI.bat (or Desktop icon)
echo   Then click the Gear icon to paste your Gemini API key!
echo ==================================================
pause
