"""Контекстное меню для ошибок языка и орфографии.

Модуль расширяет стандартное контекстное меню
:class:`~PySide6.QtWidgets.QTextEdit` подсказками по слову под курсором.
Логика не строит меню целиком — она встраивает дополнительные пункты
в уже существующее меню Qt.

Два источника ошибок:

- **LanguageTool** — грамматика, стиль, пунктуация. Приходит с
  сообщением об ошибке и списком вариантов замены.
- **Орфография** (спелчекер Qt, если подключён) — с вариантами,
  но без сообщения.

Если у слова есть ошибки, добавляется разделитель, потом либо
сообщение и подменю «Исправить на», либо заглушка «(нет вариантов)».

Возвращаемое значение — не сама разметка меню, а флаг «были ли
ошибки»: вызывающий код решает, показывать ли меню или обработать
клик иначе.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QTextEdit


def _add_suggestions(menu: QMenu, suggestions: list[str], on_apply: Callable[[str], None]) -> None:
    """Добавляет подменю «Исправить на» с вариантами замены.

    Каждый вариант — отдельный :class:`~PySide6.QtGui.QAction`.
    При выборе вызывается ``on_apply`` с выбранной строкой.
    Замыкание захватывает конкретный вариант через параметр по
    умолчанию ``s=suggestion`` — без этого все действия ссылались
    бы на последний вариант в списке.

    Args:
        menu: Родительское меню.
        suggestions: Список вариантов замены.
        on_apply: Функция, которая применяет замену к слову.
    """
    submenu = menu.addMenu("Исправить на")
    for suggestion in suggestions:
        action = QAction(suggestion, menu)
        action.triggered.connect(lambda _checked=False, s=suggestion: on_apply(s))
        submenu.addAction(action)


def _add_disabled(menu: QMenu, text: str) -> None:
    """Добавляет неактивный пункт меню (для сообщений и заглушек).

    Args:
        menu: Родительское меню.
        text: Текст пункта.
    """
    action = QAction(text, menu)
    action.setEnabled(False)
    menu.addAction(action)


def build_error_menu(
        editor: QTextEdit,
        menu: QMenu,
        word_start: int,
        word_end: int,
        *,
        spell_errors: list,
        language_errors: list,
        on_apply: Callable[[str], None],
) -> bool:
    """Добавляет в меню подсказки для слова под курсором.

    Проверяет сначала ошибки языка, потом орфографии — у них разные
    приоритеты: ошибка языка обычно информативнее, чем подсказка
    орфографии. Останавливается на первом совпадении: одному слову
    соответствует не больше одного набора подсказок.

    Формат ошибки — кортеж ``(start, end, message, suggestions)``.
    Совпадение определяется по позициям: слово под курсором имеет
    те же ``start``/``end``, что и ошибка.

    Args:
        editor: Редактор, которому принадлежит меню. Сейчас не
            используется, но сохранён в сигнатуре для будущих
            модификаций (например, для показа границ слова).
        menu: Меню, в которое добавляются пункты.
        word_start: Начало слова под курсором.
        word_end: Конец слова под курсором.
        spell_errors: Список ошибок орфографии.
        language_errors: Список ошибок языка.
        on_apply: Функция ``on_apply(replacement: str)``, которая
            применяет выбранную замену.

    Returns:
        ``True``, если для слова нашлись ошибки и в меню были
        добавлены пункты. ``False``, если слово чистое.
    """
    for start, end, message, suggestions in language_errors:
        if start == word_start and end == word_end:
            menu.addSeparator()
            if message:
                _add_disabled(menu, message)
            if suggestions:
                _add_suggestions(menu, suggestions, on_apply)
            else:
                _add_disabled(menu, "(нет вариантов)")
            return True

    for start, end, _word, suggestions in spell_errors:
        if start == word_start and end == word_end:
            menu.addSeparator()
            if suggestions:
                _add_suggestions(menu, suggestions, on_apply)
            else:
                _add_disabled(menu, "(нет вариантов)")
            return True

    return False
