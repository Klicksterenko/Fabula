"""Детектор зацикливания текста (фрагментарного повторения и дрейфа).

Расширенная версия: помимо частотного N-граммного анализа добавлены
проверка лексического разнообразия (TTR) и детектор «пения» —
непосредственно повторяющихся соседних N-грамм (ABAB).

Класс не привязан к Qt или WebView. Это чистая логика, что позволяет
тестировать его изолированно.
"""

from __future__ import annotations

import collections
from typing import List, Optional


class RepetitionGuard:
    """Отслеживает зацикливание текста на основе скользящего окна.

    Три независимых механизма срабатывания (любой включает True):

    1. N-граммный: какая-либо N-грамма повторяется `threshold` раз.
       Порог адаптивный — для коротких N-грамм выше, для длинных ниже.
    2. TTR: доля уникальных слов в последних `ttr_window` словах
       падает ниже `ttr_threshold`.
    3. Adjacent: две N-граммы подряд встречаются дважды (ABAB).

    Атрибуты:
        window_size: Размер скользящего окна в словах.
        ngram_size: Длина N-граммы.
        threshold: Базовый порог повторов N-граммы.
        ttr_window: Размер окна для подсчёта TTR.
        ttr_threshold: Минимально допустимый TTR.
        last_trigger: Словарь с деталями последнего срабатывания
            (``{"type": "ngram"|"ttr"|"adjacent", ...}``) или ``None``.
    """

    def __init__(
            self,
            window_size: int = 150,
            ngram_size: int = 3,
            threshold: int = 5,
            ttr_window: int = 80,
            ttr_threshold: float = 0.30,
    ) -> None:
        self.window_size = window_size
        self.ngram_size = ngram_size
        self.threshold = threshold
        self.ttr_window = ttr_window
        self.ttr_threshold = ttr_threshold

        self._buffer: List[str] = []
        self._ngram_counts: collections.Counter = collections.Counter()
        self.last_trigger: Optional[dict] = None

    # ------------------------------------------------------------------ private

    def _effective_threshold(self) -> int:
        """Адаптивный порог: короткие N-граммы чаще повторяются естественно."""
        if self.ngram_size <= 2:
            return max(8, self.threshold)
        if self.ngram_size == 3:
            return max(5, self.threshold)
        if self.ngram_size == 4:
            return max(4, self.threshold)
        return max(3, self.threshold)

    def _check_adjacent(self) -> Optional[dict]:
        """ABAB-проверка: две одинаковые N-граммы подряд."""
        n = self.ngram_size
        if len(self._buffer) < 2 * n:
            return None
        consecutive = 0
        for i in range(len(self._buffer) - 2 * n + 1):
            a = tuple(self._buffer[i:i + n])
            b = tuple(self._buffer[i + n:i + 2 * n])
            if a == b:
                consecutive += 1
                if consecutive >= 2:  # AB AB AB
                    return {"type": "adjacent", "ngram": " ".join(a)}
            else:
                consecutive = 0
        return None

    # ------------------------------------------------------------------ public

    def process_new_text(self, full_text: str) -> bool:
        """Обрабатывает весь текущий текст и проверяет на зацикливание.

        Args:
            full_text: Полный текст сообщения (или reasoning).

        Returns:
            True, если зацикливание обнаружено.
        """
        self.last_trigger = None
        words = full_text.split()

        if len(words) < self.ngram_size:
            return False

        current_window = words[-self.window_size:]

        # Окно не изменилось — не пересчитываем
        if current_window == self._buffer:
            return False

        self._buffer = current_window
        self._ngram_counts.clear()

        for i in range(len(self._buffer) - self.ngram_size + 1):
            ngram = tuple(self._buffer[i:i + self.ngram_size])
            self._ngram_counts[ngram] += 1

        # 1) N-граммная частота
        if self._ngram_counts:
            most_common, count = self._ngram_counts.most_common(1)[0]
            if count >= self._effective_threshold():
                self.last_trigger = {
                    "type": "ngram",
                    "ngram": " ".join(most_common),
                    "count": count,
                }
                return True

        # 2) ABAB-«пение»
        adjacent = self._check_adjacent()
        if adjacent:
            self.last_trigger = adjacent
            return True

        # 3) Лексическое разнообразие (TTR)
        if len(self._buffer) >= self.ttr_window:
            tail = self._buffer[-self.ttr_window:]
            ttr = len(set(tail)) / len(tail)
            if ttr < self.ttr_threshold:
                self.last_trigger = {"type": "ttr", "ttr": round(ttr, 3)}
                return True

        return False

    def reset(self) -> None:
        """Сбрасывает состояние. Вызывать перед новой генерацией."""
        self._buffer.clear()
        self._ngram_counts.clear()
        self.last_trigger = None
