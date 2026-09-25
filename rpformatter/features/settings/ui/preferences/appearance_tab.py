from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QLabel, QSpinBox, QVBoxLayout,
)

from rpformatter.core.stores.app_preferences_store import AppPreferences, AppPreferencesStore
from .base import PreferencesTab


class AppearanceTab(PreferencesTab):
    """Семейство и размеры шрифта интерфейса и редактора."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("Шрифт интерфейса")
        title.setObjectName("SectionTitle")
        hint = QLabel("Семейство и размеры текста в панелях, диалогах и редакторе.")
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.font_family_combo = QComboBox()
        self.font_family_combo.addItems(AppPreferencesStore.FONT_FAMILIES)
        self.font_family_combo.currentTextChanged.connect(self._emit_changed)
        form.addRow("Семейство:", self.font_family_combo)

        self.font_body_spin = self._make_spin(8, 32, "Основной текст:", form)
        self.font_small_spin = self._make_spin(8, 32, "Подписи и подсказки:", form)
        self.font_heading_spin = self._make_spin(8, 32, "Заголовки секций:", form)
        self.font_title_spin = self._make_spin(8, 32, "Заголовки окон:", form)
        self.font_editor_spin = self._make_spin(10, 48, "Текст редактора:", form)

        layout.addLayout(form)
        layout.addStretch(1)

    def _make_spin(self, lo: int, hi: int, label: str, form: QFormLayout) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(lo, hi)
        spin.valueChanged.connect(self._emit_changed)
        form.addRow(label, spin)
        return spin

    def _emit_changed(self, *_):
        self.changed.emit()

    def load_from(self, prefs: AppPreferences) -> None:
        self.font_family_combo.setCurrentText(prefs.ui_font_family)
        self.font_body_spin.setValue(prefs.font_pt_body)
        self.font_small_spin.setValue(prefs.font_pt_small)
        self.font_heading_spin.setValue(prefs.font_pt_heading)
        self.font_title_spin.setValue(prefs.font_pt_title)
        self.font_editor_spin.setValue(prefs.font_pt_editor)

    def collect_into(self, data: dict) -> None:
        data["ui_font_family"] = self.font_family_combo.currentText().strip() or "Bahnschrift"
        data["font_pt_body"] = self.font_body_spin.value()
        data["font_pt_small"] = self.font_small_spin.value()
        data["font_pt_heading"] = self.font_heading_spin.value()
        data["font_pt_title"] = self.font_title_spin.value()
        data["font_pt_editor"] = self.font_editor_spin.value()
