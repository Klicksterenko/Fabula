from __future__ import annotations

import re

from rpformatter.core.typography import TypographyOptions, improve_typography


def normalize_paragraph_gaps(text: str, cursor_pos: int) -> tuple[str, int]:
    """Заменяет 3+ подряд идущих \\n на ровно два.

    Возвращает нормализованный текст и новую позицию курсора.
    """
    if "\n\n\n" not in text:
        return text, cursor_pos

    normalized = re.sub(r"\n{3,}", "\n\n", text)
    normalized_prefix = re.sub(r"\n{3,}", "\n\n", text[:cursor_pos])
    return normalized, len(normalized_prefix)


def apply_typography(
        raw_text: str,
        warning_enabled: bool = False,
        warning_prompt: str = "",
        *,
        typography_enabled: bool = True,
        typography_options: TypographyOptions | None = None,
) -> str:
    """Применяет типографику и опционально добавляет предупреждение."""
    stripped = raw_text.rstrip()
    if typography_enabled:
        formatted = improve_typography(stripped, typography_options or TypographyOptions())
    else:
        formatted = stripped

    if warning_enabled and "[ Warning: " not in formatted:
        formatted += f"\n\n[ Warning: {warning_prompt} ]"

    return formatted
