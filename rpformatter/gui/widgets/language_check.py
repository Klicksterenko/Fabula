# gui/widgets/language_check.py
import threading
import time
from typing import Dict, List, Tuple

import language_tool_python
from PySide6.QtCore import QObject, Signal


class LanguageCheckerManager(QObject):
    """
    Управляет асинхронной проверкой грамматики, стиля и пунктуации через LanguageTool.
    """
    errors_ready = Signal(list)  # сигнал с ошибками для текущего текста

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tool = None
        self._init_language_tool()

        # Кэш для быстрых повторных проверок идентичного текста
        self._cache: Dict[str, Tuple[List, float]] = {}
        self._cache_ttl = 10.0  # в секундах
        self._current_text = ""
        self._check_lock = threading.Lock()

    def _init_language_tool(self):
        """Инициализация LanguageTool для русского и английского языков."""
        try:
            self._tool = language_tool_python.LanguageTool('ru-RU')
        except Exception as e:
            print(f"LanguageTool init failed: {e}")
            self._tool = None

    def schedule_check(self, text: str):
        """Запускает проверку в отдельном потоке."""
        if not self._tool:
            return
        self._current_text = text
        threading.Thread(target=self._check_async, daemon=True).start()

    def _check_async(self):
        """Проверка в отдельном потоке."""
        with self._check_lock:
            matches = self._check_text_cached(self._current_text)
            self.errors_ready.emit(matches)

    def _check_text_cached(self, text: str) -> List[Tuple[int, int, str, List[str]]]:
        """Проверяет текст с кэшированием результатов."""
        if not text:
            return []
        # Проверяем кэш
        if text in self._cache:
            cached_matches, timestamp = self._cache[text]
            if time.time() - timestamp < self._cache_ttl:
                return cached_matches

        # Получаем ошибки от LanguageTool
        try:
            raw_matches = self._tool.check(text)
        except Exception as e:
            print(f"Error during grammar check: {e}")
            return []

        # Преобразуем в единый формат: (start, end, message, suggestions)
        matches = [
            (
                m.offset,
                m.offset + m.error_length,
                m.message.split('\n')[0],  # берём только первое сообщение
                m.replacements[:5]
            )
            for m in raw_matches
            if m.error_length > 0
        ]

        # Сохраняем в кэш
        self._cache[text] = (matches, time.time())
        return matches

    def shutdown(self):
        """Останавливает LanguageTool сервер."""
        if self._tool:
            self._tool.close()
