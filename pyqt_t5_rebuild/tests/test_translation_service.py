from translator.translation_service import TranslationService


class FakeTokenizer:
    def __call__(self, text, add_special_tokens=False, **kwargs):
        tokens = text.replace("\n", " ").split()
        if not tokens:
            tokens = list(text)
        return {"input_ids": list(range(len(tokens)))}


def test_split_text_keeps_short_text_as_one_chunk():
    chunks = TranslationService.split_text_for_model(
        "Hello world.", FakeTokenizer(), "zh"
    )

    assert chunks == ["Hello world."]


def test_split_text_splits_long_text_without_dropping_content():
    text = " ".join(f"word{i}" for i in range(700))
    chunks = TranslationService.split_text_for_model(text, FakeTokenizer(), "zh")

    assert len(chunks) > 1
    assert "word0" in chunks[0]
    assert "word699" in chunks[-1]


def test_same_language_returns_original_text(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("model should not be loaded for same-language text")

    monkeypatch.setattr(TranslationService, "_load_model", fail_if_called)

    assert TranslationService.translate("hello", "en", "en") == "hello"
