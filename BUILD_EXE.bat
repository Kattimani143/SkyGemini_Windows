@echo off
setlocal
title Build Standalone SkyGemini.exe
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    call "%~dp0SETUP_WINDOWS.bat"
)

call ".venv\Scripts\activate.bat"
echo Installing PyInstaller...
pip install pyinstaller

echo Building dist\SkyGemini.exe...
pyinstaller --noconfirm --clean --onefile --windowed ^
    --name SkyGemini ^
    --hidden-import=pynput.keyboard._win32 ^
    --hidden-import=pynput.mouse._win32 ^
    --hidden-import=pyttsx3.drivers.sapi5 ^
    --hidden-import=sounddevice ^
    main.py

echo.
if exist "dist\SkyGemini.exe" (
    echo [SUCCESS] Standalone EXE built at: %~dp0dist\SkyGemini.exe
) else (
    echo [ERROR] Build failed. Check output above.
)
pause
