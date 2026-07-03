@echo off
setlocal

cd /d "%~dp0"

if not exist "models\config.json" (
    echo Local model files were not found.
    echo Run "python download_models.py" before building an offline release.
    exit /b 1
)

uv sync --extra build
if errorlevel 1 exit /b 1

uv run pyinstaller --noconfirm build.spec
if errorlevel 1 exit /b 1

echo Build complete: dist\LocalTranslator\LocalTranslator.exe
