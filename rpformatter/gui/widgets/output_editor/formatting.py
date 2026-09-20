# output_editor/formatting.py
from __future__ import annotations

import re

from rpformatter.core.typography import TypographyOptions, improve_typography


def normalize_paragraph_gaps(text: str, cursor_pos: int) -> tuple[str, int]:
    """
    Заменяет три и более подряд идущих символа перевода строки на ровно два.
    Возвращает нормализованный текст и новую позицию курсора.

    :param text: исходный текст редактора
    :param cursor_pos: текущая позиция курсора в исходном тексте
    :return: кортеж (нормализованный текст, новая позиция курсора)
    """
    if "\n\n\n" not in text:
        return text, cursor_pos

    # Заменяем последовательности из трёх и более \n на две
    normalized = re.sub(r"\n{3,}", "\n\n", text)

    # Пересчитываем позицию курсора: применяем ту же замену к префиксу до курсора
    prefix = text[:cursor_pos]
    normalized_prefix = re.sub(r"\n{3,}", "\n\n", prefix)
    new_cursor_pos = len(normalized_prefix)

    return normalized, new_cursor_pos


def apply_typography(
    raw_text: str,
    rules_enabled: bool = False,
    warning_enabled: bool = False,
    warning_prompt: str = "",
    *,
    typography_enabled: bool = True,
    typography_options: TypographyOptions | None = None,
) -> str:
    """
    Применяет улучшенную типографику и опционально добавляет системные правила
    и предупреждение.

    :param raw_text: исходный текст (может содержать лишние пробелы в конце)
    :param rules_enabled: если True, вставляет мета-правила в начале
    :param default_meta: строка с правилами (например, "[System: ...]")
    :param warning_enabled: если True, добавляет предупреждение в конец
    :param warning_prompt: текст предупреждения
    :return: готовая строка для копирования/отправки
    """
    # Убираем пробелы справа и применяем типографику
    stripped = raw_text.rstrip()
    if typography_enabled:
        formatted = improve_typography(stripped, typography_options or TypographyOptions())
    else:
        formatted = stripped

    # Добавляем предупреждение (если включено и его ещё нет в тексте)
    if warning_enabled and "[ Warning: " not in formatted:
        formatted += f"\n\n[ Warning: {warning_prompt} ]"

    return formatted
