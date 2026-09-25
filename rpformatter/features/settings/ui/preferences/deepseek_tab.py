from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout, QLabel, QSpinBox, QVBoxLayout

from rpformatter.core.stores.app_preferences_store import AppPreferences
from .base import PreferencesTab


class DeepSeekTab(PreferencesTab):
    """Масштаб страницы и шрифт встроенного WebView."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("Встроенный чат DeepSeek")
        title.setObjectName("SectionTitle")
        hint = QLabel("Масштаб страницы и размер шрифта сообщений в WebView.")
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)

        self.zoom_spin = QDoubleSpinBox()
        self.zoom_spin.setRange(0.5, 3.0)
        self.zoom_spin.setSingleStep(0.05)
        self.zoom_spin.setDecimals(2)
        self.zoom_spin.valueChanged.connect(self._emit_changed)
        form.addRow("Масштаб страницы:", self.zoom_spin)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(10, 32)
        self.font_spin.setSuffix(" px")
        self.font_spin.valueChanged.connect(self._emit_changed)
        form.addRow("Размер шрифта в чате:", self.font_spin)

        layout.addLayout(form)
        layout.addStretch(1)

    def _emit_changed(self, *_):
        self.changed.emit()

    def load_from(self, prefs: AppPreferences) -> None:
        self.zoom_spin.setValue(prefs.deepseek_zoom)
        self.font_spin.setValue(prefs.deepseek_font_size_px)

    def collect_into(self, data: dict) -> None:
        data["deepseek_zoom"] = self.zoom_spin.value()
        data["deepseek_font_size_px"] = self.font_spin.value()
