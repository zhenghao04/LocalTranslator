# LocalTranslator

<div align="center">
  <img src="ui/logo_with_txt.png" width="500" alt="LocalTranslator">
  <h4>
    <a href="README.md">中文</a>
    <span> | </span>
    <a href="README_EN.md">English</a>
  </h4>
</div>

LocalTranslator is a PyQt6 desktop translator powered by a local T5 model. It supports translation between Chinese, English, and Russian. The app is offline-first and does not silently download model files.

## Features

- Local AI translation with `utrobinmv/t5_translate_en_ru_zh_small_1024`
- Offline-first model loading from `models/`
- Cached model loading after the first translation
- Automatic chunking for long text
- Desktop controls for theme switching, copying, language swap, and cancellation
- PyInstaller and NSIS packaging scripts

<img src="ui/demo.gif" width="500" alt="LocalTranslator demo">

## Quick Start

```bash
git clone https://github.com/zstar1003/LocalTranslator.git
cd LocalTranslator
uv sync
python download_models.py
python main.py
```

`download_models.py` stores the model in the project-level `models/` directory. The first download needs network access; after that, the app can run offline.

## Optional Auto Download

By default, the app shows a clear error when the local model is missing. For development, you can allow automatic model download with:

```bash
set LOCALTRANSLATOR_ALLOW_DOWNLOAD=1
python main.py
```

Automatically downloaded models are stored in the user data directory.

## Build Executable

Download the model before building an offline release:

```bash
python download_models.py
package_all.bat
```

Output:

```text
dist/LocalTranslator/LocalTranslator.exe
```

## Create Installer

Install NSIS, add `makensis` to PATH, then run:

```bash
create_installer.bat
```

Output:

```text
LocalTranslator_Setup.exe
```

## Logs

Packaged builds run without a console. Logs are written to:

```text
%LOCALAPPDATA%/LocalTranslator/logs/app.log
```

## Development

```bash
uv sync --extra dev
uv run pytest
uv run black .
uv run isort .
```

## License

This project is licensed under AGPL-3.0-only.
