from __future__ import annotations

from typing import Callable

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QTextEdit


def _add_suggestions(menu: QMenu, suggestions: list[str], on_apply: Callable[[str], None]) -> None:
    submenu = menu.addMenu("Исправить на")
    for suggestion in suggestions:
        action = QAction(suggestion, menu)
        action.triggered.connect(lambda _checked=False, s=suggestion: on_apply(s))
        submenu.addAction(action)


def _add_disabled(menu: QMenu, text: str) -> None:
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

    Возвращает True, если для слова нашлись ошибки.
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
