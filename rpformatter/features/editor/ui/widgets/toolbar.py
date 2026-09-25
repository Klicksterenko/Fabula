from __future__ import annotations

from typing import Callable, Optional

import qtawesome as qta
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QWidget

from rpformatter.app.theme import EDITOR_QSS, format_action_tooltip
from rpformatter.shared.shortcuts import shortcut_label

_BUTTONS: list[tuple[str, str, str]] = [
    ("action", "Шаблон действия между звёздочками", "fa5s.fist-raised"),
    ("speech", "Реплика от имени выбранного персонажа", "fa5s.comment"),
    (
        "adv_speech",
        "Реплика от имени выбранного персонажа с уточнением чувств, тембра и ощущений",
        "fa5s.comment-dots",
    ),
    ("ooc", "Заметка вне персонажа", "fa5s.user-secret"),
    ("quote", "Вставить цитату (например, текст записки)", "fa5s.quote-left"),
    ("template", "Шаблон текста", "fa5s.stamp"),
    ("translate", "Переводчик: перевести, вставить или заменить выделение", "fa5s.language"),
    ("history", "Последние 10 собранных текстов", "fa5s.history"),
    ("build", "Типографика и копирование в буфер (только вкладка Редактор)", "fa5s.copy"),
    ("build_send", "Собрать, скопировать и отправить в DeepSeek", "fa5s.paper-plane"),
]


class EditorToolbar(QWidget):
    """Панель инструментов с кнопками действий и чекбоксами."""

    def __init__(
            self,
            callbacks: dict[str, Callable[[], None]],
            parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._callbacks = callbacks
        self._buttons: dict[str, QPushButton] = {}
        self.rules_checkbox: Optional[QCheckBox] = None
        self.warning_checkbox: Optional[QCheckBox] = None

        self._setup_ui()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        self.setObjectName("rp_editor_toolbar")
        self.setStyleSheet(EDITOR_QSS)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        layout.setSpacing(12)

        self._create_buttons(layout)
        layout.addStretch(1)

    def _create_buttons(self, layout: QHBoxLayout) -> None:
        for key, tip_text, icon_name in _BUTTONS:
            layout.addWidget(self._make_button(key, tip_text, icon_name))

        self.warning_checkbox = QCheckBox("Предупреждение")
        self.warning_checkbox.setChecked(False)
        self.warning_checkbox.setStyleSheet(EDITOR_QSS)
        layout.addWidget(self.warning_checkbox)

    def _make_button(self, key: str, tip_text: str, icon_name: str) -> QPushButton:
        btn = QPushButton()
        btn.setIcon(qta.icon(icon_name, color="#d4d4d4"))
        btn.setIconSize(QSize(16, 16))
        btn.setStyleSheet(EDITOR_QSS)

        callback = self._callbacks.get(key)
        if callback:
            btn.clicked.connect(callback)

        btn.setToolTip(
            format_action_tooltip(
                key.replace("_", " ").capitalize(),
                shortcut_label(key),
                tip_text,
            )
        )
        self._buttons[key] = btn
        return btn

    # ------------------------------------------------------------------
    # Состояние
    # ------------------------------------------------------------------

    def set_editor_mode_active(self, active: bool) -> None:
        """Показывает/скрывает элементы, доступные только во вкладке «Редактор»."""
        for name in ("build", "rules_checkbox", "warning_checkbox"):
            widget = self._buttons.get(name) or getattr(self, name, None)
            if widget is not None:
                widget.setVisible(active)
