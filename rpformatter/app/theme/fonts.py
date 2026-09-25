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
    font = QFont(prefs.UI_FONT_FAMILY, point_size)
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return font


def app_font() -> QFont:
    return ui_font(prefs.FONT_PT_BODY)


def apply_panel_ui_fonts(root: QWidget) -> None:
    """Единый крупный шрифт для диалогов и боковых панелей."""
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
