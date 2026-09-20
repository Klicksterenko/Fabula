import json
import os
import threading
import time
from typing import List, Tuple

from spellchecker import SpellChecker
from PySide6.QtCore import QObject, Signal


class SpellCheckerManager(QObject):
    """Асинхронная проверка орфографии в отдельном потоке."""

    errors_ready = Signal(list)  # сигнал с ошибками

    def __init__(self, parent=None):
        super().__init__(parent)
        self._checker_ru = SpellChecker(language='ru')
        self._checker_en = SpellChecker(language='en')

        self._user_dict_path = os.path.join(
            os.path.expanduser("~"), ".rpformatter_user_dict.json"
        )
        self._user_words = set()
        self._load_user_dict()
        self._add_user_words_to_checkers()

        self._current_text = ""
        self._check_lock = threading.Lock()
        self._cache: dict[str, Tuple[List, float]] = {}
        self._cache_ttl = 10.0

    def schedule_check(self, text: str):
        """Запускает проверку в фоновом потоке."""
        self._current_text = text
        threading.Thread(target=self._check_async, daemon=True).start()

    def _check_async(self):
        with self._check_lock:
            errors = self._check_text_cached(self._current_text)
            self.errors_ready.emit(errors)

    def _check_text_cached(self, text: str) -> List[Tuple[int, int, str, List[str]]]:
        if not text:
            return []
        # Кэш
        if text in self._cache:
            cached, ts = self._cache[text]
            if time.time() - ts < self._cache_ttl:
                return cached
        errors = self._check_text_sync(text)
        self._cache[text] = (errors, time.time())
        return errors

    def _check_text_sync(self, text: str) -> List[Tuple[int, int, str, List[str]]]:
        """Синхронная проверка (выполняется в потоке)."""
        if not text:
            return []

        errors = []
        words = self._extract_words_with_positions(text)

        for start, end, word in words:
            if len(word) < 3 or any(c.isdigit() for c in word):
                continue

            # Определяем язык
            is_cyrillic = any(('а' <= c.lower() <= 'я') or c.lower() == 'ё' for c in word)
            checker = self._checker_ru if is_cyrillic else self._checker_en

            if word.lower() in self._user_words:
                continue

            if not checker.known([word]):
                suggestions = checker.candidates(word)
                if suggestions and len(suggestions) > 5:
                    suggestions = list(suggestions)[:5]
                errors.append((start, end, word, list(suggestions or [])))

        return errors

    def add_word_to_user_dict(self, word: str):
        word_lower = word.lower()
        if word_lower in self._user_words:
            return
        self._user_words.add(word_lower)
        self._save_user_dict()
        self._checker_ru.word_frequency.add(word_lower)
        self._checker_en.word_frequency.add(word_lower)

    def _extract_words_with_positions(self, text: str) -> List[Tuple[int, int, str]]:
        import re
        pattern = re.compile(r"[\w'-]+", re.UNICODE)
        words = []
        for match in pattern.finditer(text):
            start, end = match.span()
            word = match.group()
            words.append((start, end, word))
        return words

    def _load_user_dict(self):
        if os.path.exists(self._user_dict_path):
            try:
                with open(self._user_dict_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._user_words = set(data.get('words', []))
            except Exception:
                self._user_words = set()
        else:
            self._user_words = set()

    def _save_user_dict(self):
        try:
            with open(self._user_dict_path, 'w', encoding='utf-8') as f:
                json.dump({'words': list(self._user_words)}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _add_user_words_to_checkers(self):
        for w in self._user_words:
            self._checker_ru.word_frequency.add(w)
            self._checker_en.word_frequency.add(w)