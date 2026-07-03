import logging

from PyQt6.QtCore import QThread, pyqtSignal

from translator.config import TEXT_TRANSLATION_CANCELLED
from translator.translation_service import (
    ModelNotFoundError,
    TranslationCancelled,
    TranslationService,
)

logger = logging.getLogger(__name__)


class TranslationThread(QThread):
    translation_done = pyqtSignal(str)
    progress_update = pyqtSignal(int)

    def __init__(self, text: str, source_lang: str, target_lang: str):
        super().__init__()
        self.text = text
        self.source_lang = source_lang
        self.target_lang = target_lang

    def run(self):
        try:
            translated_text = TranslationService.translate(
                self.text,
                self.source_lang,
                self.target_lang,
                progress_callback=self.progress_update.emit,
                cancel_callback=self.isInterruptionRequested,
            )
            self.progress_update.emit(100)
            self.translation_done.emit(translated_text)
        except TranslationCancelled:
            self.progress_update.emit(0)
            self.translation_done.emit(TEXT_TRANSLATION_CANCELLED)
        except ModelNotFoundError as exc:
            logger.warning("Model is missing: %s", exc)
            self.progress_update.emit(0)
            self.translation_done.emit(f"翻译出错: {exc}")
        except Exception as exc:
            logger.exception("Translation failed")
            self.progress_update.emit(0)
            self.translation_done.emit(f"翻译出错: {exc}")
