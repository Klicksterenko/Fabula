# output_editor/toolbar.py
from __future__ import annotations

from typing import Callable, Optional

import qtawesome as qta
import easyaccess as ea

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QPushButton,
    QWidget,
)

from rpformatter.gui.theme import (
    EDITOR_QSS,
    format_action_tooltip,
)
from rpformatter.gui.widgets.output_editor.shortcuts import shortcuts_map


class EditorToolbar(QWidget):
    """Панель инструментов с кнопками действий и чекбоксами."""

    def __init__(
        self,
        callbacks: dict[str, Callable[[], None]],
        parent: Optional[QWidget] = None,
    ):
        """
        :param callbacks: словарь с функциями обратного вызова для кнопок.
            Ожидаемые ключи:
            - 'action'        -> вставка действия
            - 'speech'        -> вставка речи
            - 'adv_speech'    -> вставка расширенной речи
            - 'ooc'           -> вставка OOC
            - 'history'       -> показать историю
            - 'build'         -> собрать и скопировать
            - 'build_send'    -> собрать и отправить
            - 'translate'     -> переводчик
        """
        super().__init__(parent)
        self._callbacks = callbacks
        self._buttons: dict[str, QPushButton] = {}
        self.rules_checkbox: Optional[QCheckBox] = None
        self.warning_checkbox: Optional[QCheckBox] = None

        self._setup_ui()

    def _setup_ui(self) -> None:
        """Создаёт и размещает элементы панели."""
        self.setObjectName("rp_editor_toolbar")
        self.setStyleSheet(EDITOR_QSS)

        # Основной layout
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        layout.setSpacing(12)

        # Создаём кнопки
        self._create_buttons(layout)

        # Добавляем растяжку справа
        layout.addStretch(1)

    def _create_buttons(self, layout: QHBoxLayout) -> None:
        """Создаёт кнопки и чекбоксы, добавляет их в layout."""
        # Конфигурация кнопок
        button_configs = [
            ("action", "Шаблон действия между звёздочками", "fa5s.fist-raised"),
            ("speech", "Реплика от имени выбранного персонажа", "fa5s.comment"),
            ("adv_speech", "Реплика от имени выбранного персонажа с уточнением чувств, тембра и ощущений", "fa5s.comment-dots"),
            ("ooc", "Заметка вне персонажа", "fa5s.user-secret"),
            ("quote", "Вставить цитату (например, текст записки)", "fa5s.quote-left"),
            ("template", "Шаблон текста", "fa5s.stamp"),
            ("translate", "Переводчик: перевести, вставить или заменить выделение", "fa5s.language"),
            ("history", "Последние 10 собранных текстов", "fa5s.history"),
            ("build", "Типографика и копирование в буфер (только вкладка Редактор)", "fa5s.copy"),
            ("build_send", "Собрать, скопировать и отправить в DeepSeek", "fa5s.paper-plane"),
        ]

        for key, tip_text, icon_name in button_configs:
            btn = QPushButton()
            btn.setIcon(qta.icon(icon_name, color="#d4d4d4"))
            btn.setIconSize(QSize(16, 16))
            btn.setStyleSheet(EDITOR_QSS)

            callback = self._callbacks.get(key)
            if callback:
                btn.clicked.connect(callback)

            shortcut = ea.get_value(key).from_(shortcuts_map)

            # Формируем красивую подсказку
            tooltip = format_action_tooltip(
                key.replace("_", " ").capitalize(),
                shortcut,
                tip_text,
            )
            btn.setToolTip(tooltip)

            layout.addWidget(btn)
            self._buttons[key] = btn

        # Чекбокс "Вставлять предупреждение"
        self.warning_checkbox = QCheckBox("Предупреждение")
        self.warning_checkbox.setChecked(False)
        self.warning_checkbox.setStyleSheet(EDITOR_QSS)
        layout.addWidget(self.warning_checkbox)

    def set_editor_mode_active(self, active: bool) -> None:
        """
        Переключает видимость элементов, доступных только для вкладки "Редактор".
        (кнопка "build" и оба чекбокса)
        """
        build_btn = self._buttons.get("build")
        if build_btn:
            build_btn.setVisible(active)
        if self.rules_checkbox:
            self.rules_checkbox.setVisible(active)
        if self.warning_checkbox:
            self.warning_checkbox.setVisible(active)