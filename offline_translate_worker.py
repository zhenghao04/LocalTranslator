# -*- coding: utf-8 -*-
"""Persistent Argos Translate worker used by quick_translator.py."""

from __future__ import annotations

import json
import sys


def write(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> int:
    try:
        import argostranslate.translate

        installed_languages = argostranslate.translate.get_installed_languages()
        pairs = []
        for language in installed_languages:
            for translation in language.translations_from:
                pairs.append(f"{language.code}->{translation.to_lang.code}")
        write({"ready": True, "pairs": sorted(pairs)})
    except Exception as exc:
        write({"ready": False, "error": f"Argos 初始化失败：{exc}"})
        return 1

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            if request.get("quit"):
                return 0

            text = str(request["text"])
            source = str(request["source"])
            target = str(request["target"])
            translated = argostranslate.translate.translate(text, source, target)
            write({"ok": True, "translated": translated})
        except Exception as exc:
            write({"ok": False, "error": str(exc)})

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
