from translator.translation_service import TranslationService


def main() -> None:
    result = TranslationService.translate(
        "Hello, this is a quick model test.",
        source_lang="en",
        target_lang="zh",
        progress_callback=lambda value: print(f"progress: {value}%"),
    )
    print(result)


if __name__ == "__main__":
    main()
