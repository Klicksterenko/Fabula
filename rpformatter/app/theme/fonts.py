"""Создание и применение шрифтов интерфейса.

Модуль инкапсулирует работу с :class:`QFont`: фабрики :func:`ui_font` и
:func:`app_font` создают шрифт нужного размера, а :func:`apply_panel_ui_fonts`
рекурсивно назначает шрифты виджетам по их ``objectName()``.

Фактические размеры берутся из :mod:`rpformatter.app.theme.preferences` —
то есть из текущих пользовательских настроек. Прямое обращение к
константам :mod:`constants` не производится.
"""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QWidget,
)

from . import preferences as prefs


def ui_font(point_size: int, *, bold: bool = False) -> QFont:
    """Создаёт шрифт интерфейса заданного размера.

    Args:
        point_size: Размер в пунктах (pt).
        bold: Если True, устанавливается начертание ``DemiBold``.

    Returns:
        Настроенный экземпляр :class:`QFont`. Семейство берётся из
        текущих пользовательских настроек.
    """
    font = QFont(prefs.UI_FONT_FAMILY, point_size)
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return font


def app_font() -> QFont:
    """Возвращает шрифт для :meth:`QApplication.setFont`.

    Соответствует размеру основного текста интерфейса. Используется
    при первичной настройке приложения и при переприменении настроек.
    """
    return ui_font(prefs.FONT_PT_BODY)


def apply_panel_ui_fonts(root: QWidget) -> None:
    """Рекурсивно назначает шрифты виджетам внутри ``root``.

    Размер шрифта определяется ``objectName()`` виджета. Виджеты без
    известного имени получают размер основного текста. Логика покрывает
    только те типы, что реально используются в диалогах и панелях:
    метки, списки, поля ввода, текстовые области, комбобоксы, кнопки
    и группы.

    Args:
        root: Корневой виджет, внутри которого нужно применить шрифты.

    Note:
        Функция вызывается после смены настроек, поэтому должна быть
        дешёвой. Обход через ``findChildren()`` линейный по числу
        потомков и выполняется только на границах жизненного цикла UI.
    """
    body = ui_font(prefs.FONT_PT_BODY)
    small = ui_font(prefs.FONT_PT_SMALL)
    heading = ui_font(prefs.FONT_PT_HEADING, bold=True)
    title = ui_font(prefs.FONT_PT_TITLE, bold=True)

    for label in root.findChildren(QLabel):
        name = label.objectName()
        if name == "DialogTitle":
            label.setFont(title)
        elif name in ("SectionTitle", "rp_sidebar_section", "character_name"):
            label.setFont(heading)
        elif name in ("FieldHint", "DialogSubtitle", "CharCounter"):
            label.setFont(small)
        else:
            label.setFont(body)

    for widget in root.findChildren(QListWidget):
        widget.setFont(body)
    for widget_type in (QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QPushButton):
        for widget in root.findChildren(widget_type):
            widget.setFont(body)
    for widget in root.findChildren(QGroupBox):
        widget.setFont(heading)