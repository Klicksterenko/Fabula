"""Форматирование текста перед сборкой и отправкой.

Модуль — часть домена фичи editor: чистые функции без зависимости
от Qt. Работает на двух уровнях:

- **Автоформат при вводе** — :func:`~rpformatter.features.editor.domain.formatting.normalize_paragraph_gaps`
  вызывается таймером в
  :class:`~rpformatter.features.editor.ui.widgets.output_editor.OutputEditor`
  после паузы в наборе, чтобы схлопнуть случайные тройные переводы
  строк в двойные.
- **Финальная сборка** — :func:`~rpformatter.features.editor.domain.formatting.apply_typography`
  вызывается по :kbd:`Ctrl+Enter`, применяет типографику из
  :class:`~rpformatter.core.typography.TypographyOptions` и опционально
  дописывает warning-блок.
"""

from __future__ import annotations

import re

from rpformatter.core.typography import TypographyOptions, improve_typography


def normalize_paragraph_gaps(text: str, cursor_pos: int) -> tuple[str, int]:
    """Заменяет последовательности из трёх и более переводов строк на два.

    Используется автоформатом: после паузы в наборе текст очищается
    от случайных пустых строк. Один перевод строки — разделитель
    реплик внутри абзаца, два — разделитель абзацев, три и больше —
    это ошибка набора, которую нужно схлопнуть до двух.

    Отдельно пересчитывается позиция курсора: после удаления лишних
    переводов строк позиция в новом тексте может отличаться от старой.
    Курсор пересчитывается через тот же regexp, применённый к префиксу
    до курсора — так сохраняется визуальное положение курсора в тексте.

    Args:
        text: Полный текст документа.
        cursor_pos: Позиция курсора в **исходном** тексте.

    Returns:
        Кортеж ``(normalized_text, new_cursor_pos)``:

        - ``normalized_text`` — текст с исправленными отступами,
        - ``new_cursor_pos`` — позиция курсора, соответствующая тому
          же месту в новом тексте.

    Note:
        Если тройных переводов строк в тексте нет, функция возвращает
        входные аргументы без изменений и не тратит время на regexp.
        Это важно, потому что функция вызывается часто, а «нормальный»
        случай — именно отсутствие тройных переводов.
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
    """Применяет типографику и опционально дописывает warning-блок.

    Финальная стадия сборки текста. Порядок операций:

    1. Обрезать пробелы в конце текста (``rstrip``).
    2. Если типографика включена — применить
       :func:`~rpformatter.core.typography.improve_typography` со
       всеми правилами из ``typography_options``.
    3. Если warning включён и блока ещё нет — дописать ``[ Warning: ... ]``
       через две пустые строки.

    Проверка ``"[ Warning: " not in formatted`` защищает от
    дублирования: если пользователь скопировал текст с уже готовым
    блоком и снова нажал :kbd:`Ctrl+Enter`, второй warning не
    появится.

    Args:
        raw_text: Текст из редактора. Пробелы в конце обрезаются.
        warning_enabled: Дописать ли warning-блок. Обычно берётся
            из чекбокса на панели инструментов.
        warning_prompt: Текст warning-блока. Игнорируется, если
            ``warning_enabled=False``.
        typography_enabled: Применять ли типографику. Если ``False``,
            текст остаётся как есть (кроме ``rstrip``) — это режим
            для пользователей, которым правила мешают.
        typography_options: Настройки отдельных правил типографики
            из
            :class:`~rpformatter.core.stores.app_preferences_store.AppPreferences`.
            Если ``None`` — применяются все правила по умолчанию.

    Returns:
        Готовый текст для отправки в DeepSeek или копирования
        в буфер обмена.
    """
    stripped = raw_text.rstrip()
    if typography_enabled:
        formatted = improve_typography(stripped, typography_options or TypographyOptions())
    else:
        formatted = stripped

    if warning_enabled and "[ Warning: " not in formatted:
        formatted += f"\n\n[ Warning: {warning_prompt} ]"

    return formatted
