@echo off
setlocal

cd /d "%~dp0"

if not exist "dist\LocalTranslator\LocalTranslator.exe" (
    echo Build output was not found.
    echo Run package_all.bat before creating the installer.
    exit /b 1
)

where makensis >nul 2>nul
if errorlevel 1 (
    echo NSIS makensis was not found in PATH.
    echo Install NSIS and add it to PATH, then run this script again.
    exit /b 1
)

makensis installer.nsi
if errorlevel 1 exit /b 1

echo Installer complete: LocalTranslator_Setup.exe
