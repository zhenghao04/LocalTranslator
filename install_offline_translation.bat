@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 install_offline_translation.py
) else (
    python install_offline_translation.py
)

echo.
pause
