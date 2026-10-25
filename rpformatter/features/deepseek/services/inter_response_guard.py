"""Детектор межответных повторов (cross-turn repetition) на базе N-грамм.

Проблема: DeepSeek V4 при длинных RP-сессиях склонна повторять целые
фрагменты из предыдущих ответов, причём не только из последнего, но
и из середины чата.

:class:`InterResponseGuard` использует подход N-граммного хеширования
для быстрой проверки. Вместо того чтобы сравнивать тексты целиком,
он нарезает историю на последовательности из `min_words` слов и
складывает их в множество (Set).

Когда поступает новый текст, guard проверяет его N-граммы на
наличие в этом множестве. Это работает за O(1) на проверку, что
позволяет проверять текст на лету во время генерации без тормозов.

Класс не привязан к Qt и тестируется изолированно.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class RepetitionMatch:
    """Результат обнаружения повтора.

    Attributes:
        matched_text: Найденный повторяющийся фрагмент.
        word_count: Количество совпавших слов (обычно равно min_words).
    """
    matched_text: str
    word_count: int


class InterResponseGuard:
    """Ищет дословные повторы между текущим и прошлыми ответами.

    Атрибуты:
        min_words: Минимальная длина совпадения в словах (по умолчанию 8).
    """

    def __init__(self, min_words: int = 8) -> None:
        self.min_words = min_words
        # Множество кортежей слов (N-грамм) из прошлых ответов
        self._history_ngrams: set[tuple[str, ...]] = set()
        # Список всех N-грамм текущего ответа, чтобы не проверять одно и то же дважды
        self._current_checked_ngrams: set[tuple[str, ...]] = set()

    def add_to_history(self, text: str) -> None:
        """Добавляет завершенный ответ в историю (индексирует его).

        Вызывается, когда ответ полностью сгенерирован и пользователь
        отправляет новое сообщение.

        Args:
            text: Полный текст прошлого ответа модели.
        """
        words = self._normalize(text)
        if len(words) < self.min_words:
            return

        for i in range(len(words) - self.min_words + 1):
            ngram = tuple(words[i:i + self.min_words])
            self._history_ngrams.add(ngram)

    def check(self, current_text: str) -> Optional[RepetitionMatch]:
        """Проверяет текущий текст на наличие повторов из истории.

        Вызывается на лету во время генерации.

        Args:
            current_text: Текст текущего ответа.

        Returns:
            :class:`RepetitionMatch` если найден повтор, иначе ``None``.
        """
        words = self._normalize(current_text)
        if len(words) < self.min_words:
            return None

        # Смотрим только на последние слова, так как текст растет постепенно.
        # Проверяем последние (min_words * 2) слов, чтобы наверняка захватить
        # только что появившееся совпадение.
        start_idx = max(0, len(words) - self.min_words * 2)

        for i in range(start_idx, len(words) - self.min_words + 1):
            ngram = tuple(words[i:i + self.min_words])

            # Если мы уже проверяли эту N-грамму в текущей генерации — пропускаем
            if ngram in self._current_checked_ngrams:
                continue

            self._current_checked_ngrams.add(ngram)

            if ngram in self._history_ngrams:
                matched = " ".join(ngram)
                return RepetitionMatch(matched_text=matched, word_count=self.min_words)

        return None

    def reset_current(self) -> None:
        """Сбрасывает состояние текущей проверки.

        Вызывается перед началом нового ответа или после перегенерации.
        """
        self._current_checked_ngrams.clear()

    @staticmethod
    def _normalize(text: str) -> list[str]:
        """Приводит текст к списку слов: нижний регистр, без пунктуации."""
        text = text.lower()
        text = re.sub(r"[^\w\s]", " ", text)
        return text.split()
