"""Построение подсветок для редактора.

Модуль — набор чистых функций: на вход позиции ошибок и диапазонов
поиска, на выход список :class:`~PySide6.QtWidgets.QTextEdit.ExtraSelection`,
который редактор применяет одним вызовом.

Три категории подсветок:

- **Поиск** — два формата: совпадения и текущее совпадение.
  Текущее выделяется ярче и подчёркивается.
- **Орфография** — красная волнистая линия.
- **Язык** — синяя волнистая линия.

Форматы создаются на уровне модуля один раз при импорте: цвета не
меняются, а создавать :class:`~PySide6.QtGui.QTextCharFormat` при
каждом вызове дорого — редактор перерисовывается часто.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QTextEdit


def _fmt(
        *,
        background: QColor | None = None,
        foreground: QColor | None = None,
        underline: QColor | None = None,
        underline_style: QTextCharFormat.UnderlineStyle | None = None,
        bold: bool = False,
) -> QTextCharFormat:
    """Собирает формат по переданным атрибутам.

    Удобная фабрика: не нужно создавать объект и вызывать set-методы
    вручную. Пропущенные атрибуты остаются значениями по умолчанию
    :class:`QTextCharFormat`.

    Args:
        background: Цвет фона.
        foreground: Цвет текста.
        underline: Цвет подчёркивания.
        underline_style: Стиль подчёркивания.
        bold: Жирное начертание.

    Returns:
        Настроенный формат.
    """
    fmt = QTextCharFormat()
    if background is not None:
        fmt.setBackground(background)
    if foreground is not None:
        fmt.setForeground(foreground)
    if underline is not None:
        fmt.setUnderlineColor(underline)
    if underline_style is not None:
        fmt.setUnderlineStyle(underline_style)
    if bold:
        fmt.setFontWeight(600)
    return fmt


_FIND_ALL = _fmt(background=QColor(255, 193, 7, 55), foreground=QColor(255, 248, 225))
_FIND_CURRENT = _fmt(
    background=QColor(25, 118, 210, 170),
    foreground=QColor(255, 255, 255),
    underline=QColor(144, 202, 249),
    underline_style=QTextCharFormat.UnderlineStyle.SingleUnderline,
    bold=True,
)
_SPELL = _fmt(underline=QColor(255, 0, 0), underline_style=QTextCharFormat.SpellCheckUnderline)
_LANG = _fmt(underline=QColor(100, 100, 255), underline_style=QTextCharFormat.SpellCheckUnderline)


def _selection(editor: QTextEdit, start: int, end: int, fmt: QTextCharFormat) -> QTextEdit.ExtraSelection:
    """Создаёт одну подсветку для диапазона текста.

    Args:
        editor: Редактор, для которого строится подсветка. Нужен,
            чтобы получить корректный курсор для диапазона.
        start: Начало диапазона.
        end: Конец диапазона.
        fmt: Формат для подсветки.

    Returns:
        :class:`~PySide6.QtWidgets.QTextEdit.ExtraSelection`, готовый
        к применению.
    """
    sel = QTextEdit.ExtraSelection()
    cursor = editor.textCursor()
    cursor.setPosition(start)
    cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
    sel.cursor = cursor
    sel.format = fmt
    return sel


def build_extra_selections(
        editor: QTextEdit,
        *,
        find_ranges: list[tuple[int, int]],
        find_current_index: int,
        spell_errors: list,
        language_errors: list,
) -> list[QTextEdit.ExtraSelection]:
    """Собирает все подсветки в один список для редактора.

    Порядок добавления определяет наложение: подсветка поиска идёт
    первой, ошибки — после. Если ошибка совпадает с найденным
    фрагментом, волнистая линия рисуется поверх жёлтого фона.

    Args:
        editor: Редактор, к которому применяются подсветки.
        find_ranges: Диапазоны совпадений поиска.
        find_current_index: Индекс текущего совпадения в
            ``find_ranges``. ``-1``, если ни одно не выбрано.
        spell_errors: Список ошибок орфографии в формате
            ``(start, end, word, suggestions)``.
        language_errors: Список ошибок языка в формате
            ``(start, end, message, suggestions)``.

    Returns:
        Список :class:`~PySide6.QtWidgets.QTextEdit.ExtraSelection`,
        готовый для :meth:`QTextEdit.setExtraSelections`.
    """
    selections: list[QTextEdit.ExtraSelection] = []

    for i, (start, end) in enumerate(find_ranges):
        fmt = _FIND_CURRENT if i == find_current_index else _FIND_ALL
        selections.append(_selection(editor, start, end, fmt))

    for start, end, _word, _suggestions in spell_errors:
        selections.append(_selection(editor, start, end, _SPELL))

    for start, end, _message, _suggestions in language_errors:
        selections.append(_selection(editor, start, end, _LANG))

    return selections
