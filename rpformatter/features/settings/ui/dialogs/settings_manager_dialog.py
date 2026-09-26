"""Отдельное окно управления RP-сеттингами.

Тонкая обёртка над
:class:`~rpformatter.features.settings.ui.settings_manager.manager_widget.SettingsManagerWidget`:
даёт ему собственное модальное окно и транслирует сигналы наружу.
Используется, когда нужно открыть редактор сеттингов отдельно —
не через панель настроек приложения.

В панели настроек приложения (:class:`~rpformatter.features.settings.ui.dialogs.app_preferences_dialog.AppPreferencesDialog`)
тот же виджет встраивается как вкладка напрямую. Разница только в
рамке: здесь ``QDialog``, там — ``QTabWidget``.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from rpformatter.app.theme import SETTINGS_DIALOG_QSS
from rpformatter.features.settings.ui.settings_manager.manager_widget import SettingsManagerWidget


class SettingsManagerDialog(QDialog):
    """Отдельное окно управления RP-сеттингами.

    Все действия делегируются вложенному
    :class:`~rpformatter.features.settings.ui.settings_manager.manager_widget.SettingsManagerWidget`.
    Сигналы виджета транслируются наружу без изменений — так
    вызывающий код не отличает случай «открыли диалог» от случая
    «открыли вкладку» и использует один обработчик.
    """

    saved = Signal()
    """Сеттинги сохранены. Слушатель должен перечитать файл с диска."""

    current_setting_changed = Signal(str)
    """Активный сеттинг изменён. Аргумент — название."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Создаёт окно и встраивает виджет сеттингов.

        Args:
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self.setObjectName("SettingsManagerDialog")
        self.setWindowTitle("Сеттинги")
        self.resize(1040, 680)
        self.setMinimumSize(880, 560)
        self.setStyleSheet(SETTINGS_DIALOG_QSS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._widget = SettingsManagerWidget(self, embedded=False)
        self._widget.saved.connect(self.saved.emit)
        self._widget.current_setting_changed.connect(self.current_setting_changed.emit)
        layout.addWidget(self._widget)

    def closeEvent(self, event) -> None:
        """Перехватывает закрытие окна для проверки несохранённых правок.

        Если в виджете есть несохранённые изменения, спрашивает
        подтверждение. Отказ отменяет закрытие. Логика — в самом
        виджете (:meth:`SettingsManagerWidget.confirm_discard_if_dirty`),
        здесь только вызов и обработка результата.

        Args:
            event: Событие закрытия Qt.
        """
        if self._widget.is_dirty() and not self._widget.confirm_discard_if_dirty():
            event.ignore()
            return
        super().closeEvent(event)
