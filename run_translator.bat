@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 quick_translator.py
) else (
    python quick_translator.py
)

if errorlevel 1 (
    echo.
    echo Failed to start Quick Translator. Make sure Python 3 is installed.
    pause
)
