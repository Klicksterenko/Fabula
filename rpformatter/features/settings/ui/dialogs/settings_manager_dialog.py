from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from rpformatter.app.theme import SETTINGS_DIALOG_QSS
from rpformatter.features.settings.ui.settings_manager.manager_widget import SettingsManagerWidget


class SettingsManagerDialog(QDialog):
    """Отдельное окно управления RP-сеттингами."""

    saved = Signal()
    current_setting_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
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
        if self._widget.is_dirty() and not self._widget.confirm_discard_if_dirty():
            event.ignore()
            return
        super().closeEvent(event)
