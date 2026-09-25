from __future__ import annotations

import qtawesome as qta
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QLabel, QPushButton


def section_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("SectionTitle")
    return label


def field_hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("FieldHint")
    label.setWordWrap(True)
    return label


def icon_button(
        icon_name: str,
        tooltip: str,
        handler,
        *,
        danger: bool = False,
) -> QPushButton:
    btn = QPushButton()
    btn.setObjectName("DangerButton" if danger else "IconToolButton")
    btn.setIcon(qta.icon(icon_name, color="#fca5a5" if danger else "#d4d4d4"))
    btn.setIconSize(QSize(14, 14))
    btn.setToolTip(tooltip)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(handler)
    return btn


def shorten(text: str, limit: int = 40) -> str:
    one_line = " ".join((text or "").split())
    if len(one_line) <= limit:
        return one_line
    return one_line[: limit - 1].rstrip() + "…"


def gender_label(gender: str) -> str:
    return {
        "male": "Мужской",
        "female": "Женский",
        "other": "Другой",
        "": "—",
    }.get(gender or "", gender or "—")
