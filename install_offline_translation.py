# -*- coding: utf-8 -*-
"""Install Argos Translate and Chinese/English offline models in a local venv."""

from __future__ import annotations

import os
import subprocess
import sys
import venv
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
VENV_DIR = BASE_DIR / ".venv-argos"
PYTHON = VENV_DIR / "Scripts" / "python.exe"


def run(command: list[str], timeout: int | None = None) -> None:
    print(" ".join(command), flush=True)
    subprocess.run(command, cwd=BASE_DIR, check=True, timeout=timeout)


def ensure_venv() -> None:
    if PYTHON.exists():
        return
    print(f"Creating virtual environment: {VENV_DIR}", flush=True)
    venv.EnvBuilder(with_pip=True).create(VENV_DIR)


def install_packages() -> None:
    run([str(PYTHON), "-m", "pip", "install", "--upgrade", "pip"], timeout=300)
    run([str(PYTHON), "-m", "pip", "install", "argostranslate"], timeout=1800)


def install_models() -> None:
    installer = r"""
import argostranslate.package

pairs = [("zh", "en"), ("en", "zh")]
argostranslate.package.update_package_index()
available = argostranslate.package.get_available_packages()

for source, target in pairs:
    package = next(
        (
            item
            for item in available
            if item.from_code == source and item.to_code == target
        ),
        None,
    )
    if package is None:
        raise SystemExit(f"No Argos package found for {source}->{target}")

    print(f"Installing Argos model {source}->{target}: {package.package_version}", flush=True)
    path = package.download()
    argostranslate.package.install_from_path(path)
"""
    run([str(PYTHON), "-c", installer], timeout=1800)


def main() -> int:
    try:
        ensure_venv()
        install_packages()
        install_models()
    except subprocess.CalledProcessError as exc:
        print(f"Offline translation install failed: {exc}", file=sys.stderr)
        return exc.returncode or 1
    except Exception as exc:
        print(f"Offline translation install failed: {exc}", file=sys.stderr)
        return 1

    print("Offline translation is ready.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
