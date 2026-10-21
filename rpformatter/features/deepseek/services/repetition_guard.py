"""Детектор зацикливания текста (фрагментарного повторения).

Модуль анализирует поток генерируемого текста и сигнализирует, если
модель начинает циклически повторять одни и те же N-граммы (например,
"Он. Начинает. Писать. Вот. Так.").

Класс не привязан к Qt или WebView. Это чистая логика, что позволяет
тестировать его изолированно.
"""

from __future__ import annotations

import collections
from typing import List


class RepetitionGuard:
    """Отслеживает зацикливание текста на основе скользящего окна.

    Использует подсчет N-грамм (последовательностей из N слов) в
    пределах последних `window_size` слов. Если какая-либо N-грамма
    встречается чаще `threshold` раз, детектор срабатывает.

    Атрибуты:
        window_size: Количество слов в скользящем окне для анализа.
        ngram_size: Размер N-граммы (количество слов в последовательности).
        threshold: Максимально допустимое количество повторов N-граммы.
    """

    def __init__(self, window_size: int = 150, ngram_size: int = 3, threshold: int = 5) -> None:
        """Инициализирует детектор.

        Args:
            window_size: Размер окна в словах. Слишком маленькое окно
                будет давать ложные срабатывания на нормальных повторах.
            ngram_size: Длина последовательности слов для поиска.
            threshold: Порог срабатывания.
        """
        self.window_size = window_size
        self.ngram_size = ngram_size
        self.threshold = threshold
        self._buffer: List[str] = []
        self._ngram_counts: collections.Counter = collections.Counter()

    def process_new_text(self, full_text: str) -> bool:
        """Обрабатывает весь текущий текст сообщения и проверяет на зацикливание.

        Этот метод вызывается при каждом обновлении DOM-дерева. Он
        берет *весь* текст сообщения, обрезает его до последних
        `window_size` слов и заново пересчитывает N-граммы. Такой подход
        гарантирует стабильность при любых пропусках или дублированиях
        данных от JS.

        Args:
            full_text: Полный текст текущего сообщения от ИИ.

        Returns:
            True, если зацикливание обнаружено, иначе False.
        """
        words = full_text.split()

        # Если текст слишком короткий, анализировать нечего
        if len(words) < self.ngram_size:
            return False

        # Обрезаем до размера окна (берем последние N слов)
        current_window = words[-self.window_size:]

        # Если окно не изменилось с прошлого раза, не тратим ресурсы
        if current_window == self._buffer:
            return False

        self._buffer = current_window
        self._ngram_counts.clear()

        # Считаем N-граммы в текущем окне
        for i in range(len(self._buffer) - self.ngram_size + 1):
            ngram = tuple(self._buffer[i:i + self.ngram_size])
            self._ngram_counts[ngram] += 1

        # Ищем самую частую N-грамму
        if self._ngram_counts:
            most_common_ngram, count = self._ngram_counts.most_common(1)[0]
            if count >= self.threshold:
                return True

        return False

    def reset(self) -> None:
        """Сбрасывает состояние детектора.

        Вызывается перед отправкой нового запроса или при перегенерации.
        """
        self._buffer.clear()
        self._ngram_counts.clear()
