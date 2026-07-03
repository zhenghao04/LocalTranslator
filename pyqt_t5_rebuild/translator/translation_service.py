from __future__ import annotations

import logging
import re
from threading import Lock

from translator.config import (
    ALLOW_ONLINE_MODEL_DOWNLOAD,
    MAX_GENERATED_TOKENS,
    MAX_MODEL_INPUT_TOKENS,
    MODEL_NAME,
    MODEL_PATHS,
    TEXT_MODEL_MISSING,
    USER_MODEL_PATH,
)

logger = logging.getLogger(__name__)


class ModelNotFoundError(RuntimeError):
    pass


class TranslationCancelled(RuntimeError):
    pass


class TranslationService:
    _lock = Lock()
    _model = None
    _tokenizer = None
    _device = "cpu"

    @classmethod
    def translate(
        cls,
        text: str,
        source_lang: str,
        target_lang: str,
        progress_callback=None,
        cancel_callback=None,
    ) -> str:
        if source_lang == target_lang:
            return text

        cls._ensure_not_cancelled(cancel_callback)
        model, tokenizer, device = cls._load_model(progress_callback)

        chunks = cls.split_text_for_model(text, tokenizer, target_lang)
        if not chunks:
            return ""

        translated_chunks = []
        total = len(chunks)

        for index, chunk in enumerate(chunks, start=1):
            cls._ensure_not_cancelled(cancel_callback)
            source_text = f"translate to {target_lang}: {chunk}"
            inputs = tokenizer(
                source_text,
                return_tensors="pt",
                max_length=MAX_MODEL_INPUT_TOKENS,
                truncation=True,
            )
            inputs = cls._move_inputs_to_device(inputs, device)

            if progress_callback:
                progress_callback(35 + int((index - 1) / total * 55))

            torch = cls._import_torch()
            with torch.inference_mode():
                generated_tokens = model.generate(
                    **inputs,
                    max_new_tokens=MAX_GENERATED_TOKENS,
                    num_beams=4,
                    early_stopping=True,
                )

            result = tokenizer.batch_decode(
                generated_tokens, skip_special_tokens=True
            )
            translated = result[0].strip() if result else ""
            prefix = f"translate to {target_lang}: "
            if translated.startswith(prefix):
                translated = translated[len(prefix) :].strip()
            translated_chunks.append(translated)

            if progress_callback:
                progress_callback(35 + int(index / total * 60))

        cls._ensure_not_cancelled(cancel_callback)
        return cls._join_chunks(translated_chunks)

    @classmethod
    def split_text_for_model(cls, text: str, tokenizer, target_lang: str) -> list[str]:
        text = text.strip()
        if not text:
            return []

        prefix_tokens = cls._token_count(tokenizer, f"translate to {target_lang}: ")
        budget = max(64, MAX_MODEL_INPUT_TOKENS - prefix_tokens - 8)

        if cls._token_count(tokenizer, text) <= budget:
            return [text]

        pieces = cls._sentence_pieces(text)
        chunks: list[str] = []
        current = ""

        for piece in pieces:
            candidate = cls._combine(current, piece)
            if candidate and cls._token_count(tokenizer, candidate) <= budget:
                current = candidate
                continue

            if current:
                chunks.append(current)
                current = ""

            if cls._token_count(tokenizer, piece) <= budget:
                current = piece.strip()
            else:
                chunks.extend(cls._split_oversized_piece(piece, tokenizer, budget))

        if current:
            chunks.append(current)

        return [chunk for chunk in chunks if chunk.strip()]

    @classmethod
    def _load_model(cls, progress_callback=None):
        with cls._lock:
            if cls._model is not None and cls._tokenizer is not None:
                if progress_callback:
                    progress_callback(25)
                return cls._model, cls._tokenizer, cls._device

            if progress_callback:
                progress_callback(10)

            model_source = cls._resolve_model_source()
            if model_source is None and not ALLOW_ONLINE_MODEL_DOWNLOAD:
                raise ModelNotFoundError(TEXT_MODEL_MISSING)

            torch = cls._import_torch()
            transformers = cls._import_transformers()
            cls._device = "cuda" if torch.cuda.is_available() else "cpu"

            source = model_source or MODEL_NAME
            logger.info("Loading translation model from %s", source)
            model = transformers.T5ForConditionalGeneration.from_pretrained(source)
            if progress_callback:
                progress_callback(18)

            tokenizer = transformers.T5Tokenizer.from_pretrained(source)
            model.to(cls._device)
            model.eval()

            if model_source is None and ALLOW_ONLINE_MODEL_DOWNLOAD:
                USER_MODEL_PATH.mkdir(parents=True, exist_ok=True)
                model.save_pretrained(USER_MODEL_PATH)
                tokenizer.save_pretrained(USER_MODEL_PATH)
                logger.info("Saved downloaded model to %s", USER_MODEL_PATH)

            cls._model = model
            cls._tokenizer = tokenizer

            if progress_callback:
                progress_callback(30)

            return cls._model, cls._tokenizer, cls._device

    @staticmethod
    def _resolve_model_source():
        for model_path in MODEL_PATHS:
            if model_path.exists() and any(model_path.iterdir()):
                return str(model_path)
        return None

    @staticmethod
    def _import_torch():
        import torch

        return torch

    @staticmethod
    def _import_transformers():
        from transformers import T5ForConditionalGeneration, T5Tokenizer

        class Transformers:
            pass

        Transformers.T5ForConditionalGeneration = T5ForConditionalGeneration
        Transformers.T5Tokenizer = T5Tokenizer
        return Transformers

    @staticmethod
    def _move_inputs_to_device(inputs, device: str):
        if hasattr(inputs, "to"):
            return inputs.to(device)
        return {
            key: value.to(device) if hasattr(value, "to") else value
            for key, value in inputs.items()
        }

    @staticmethod
    def _token_count(tokenizer, text: str) -> int:
        encoded = tokenizer(text, add_special_tokens=False)
        input_ids = encoded["input_ids"]
        if input_ids and isinstance(input_ids[0], list):
            input_ids = input_ids[0]
        return len(input_ids)

    @staticmethod
    def _sentence_pieces(text: str) -> list[str]:
        pieces = re.findall(r".+?(?:[。！？!?；;]|\n+|$)", text, flags=re.S)
        return [piece.strip() for piece in pieces if piece.strip()]

    @staticmethod
    def _combine(left: str, right: str) -> str:
        if not left:
            return right.strip()
        return f"{left} {right.strip()}"

    @classmethod
    def _split_oversized_piece(cls, text: str, tokenizer, budget: int) -> list[str]:
        separator = " " if " " in text else ""
        units = text.split() if separator else list(text)
        chunks: list[str] = []
        current = ""

        for unit in units:
            candidate = cls._combine(current, unit) if separator else current + unit
            if candidate and cls._token_count(tokenizer, candidate) <= budget:
                current = candidate
                continue

            if current:
                chunks.append(current)
            current = unit

        if current:
            chunks.append(current)

        return chunks

    @staticmethod
    def _join_chunks(chunks: list[str]) -> str:
        return "\n".join(chunk for chunk in chunks if chunk)

    @staticmethod
    def _ensure_not_cancelled(cancel_callback) -> None:
        if cancel_callback and cancel_callback():
            raise TranslationCancelled()

