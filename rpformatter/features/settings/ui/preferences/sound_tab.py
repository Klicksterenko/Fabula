from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSlider, QVBoxLayout,
)

from rpformatter.core.stores.app_preferences_store import AppPreferences
from rpformatter.features.settings.defaults import DEFAULT_SOUND_PATH
from .base import PreferencesTab


class SoundTab(PreferencesTab):
    """Звук нажатия клавиш."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("Звук нажатия клавиш")
        title.setObjectName("SectionTitle")
        hint = QLabel("Короткий звук при вводе текста в редакторе RP.")
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        self.sound_enabled_cb = QCheckBox("Включить звук печати")
        self.sound_enabled_cb.toggled.connect(self._emit_changed)
        layout.addWidget(self.sound_enabled_cb)

        volume_row = QHBoxLayout()
        volume_row.addWidget(QLabel("Громкость:"))
        self.sound_volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.sound_volume_slider.setRange(0, 100)
        self.sound_volume_slider.valueChanged.connect(self._on_volume_changed)
        volume_row.addWidget(self.sound_volume_slider, stretch=1)
        self.sound_volume_label = QLabel("50%")
        self.sound_volume_label.setObjectName("FieldHint")
        volume_row.addWidget(self.sound_volume_label)
        layout.addLayout(volume_row)

        file_row = QHBoxLayout()
        self.sound_path_edit = QLineEdit()
        self.sound_path_edit.setReadOnly(True)
        self.sound_path_edit.setPlaceholderText("Путь к .wav файлу")
        browse_btn = QPushButton("Обзор…")
        browse_btn.clicked.connect(self._browse_file)
        file_row.addWidget(self.sound_path_edit, stretch=1)
        file_row.addWidget(browse_btn)
        layout.addLayout(file_row)

        path_hint = QLabel(f"По умолчанию: {DEFAULT_SOUND_PATH}")
        path_hint.setObjectName("FieldHint")
        layout.addWidget(path_hint)
        layout.addStretch(1)

    def _emit_changed(self, *_):
        self.changed.emit()

    def _on_volume_changed(self, value: int) -> None:
        self.sound_volume_label.setText(f"{value}%")
        self._emit_changed()

    def _browse_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите звук нажатия клавиш",
            self.sound_path_edit.text() or "",
            "WAV files (*.wav);;All files (*.*)",
        )
        if path:
            self.sound_path_edit.setText(path)
            self._emit_changed()

    def load_from(self, prefs: AppPreferences) -> None:
        self.sound_enabled_cb.setChecked(prefs.typing_sound_enabled)
        self.sound_volume_slider.setValue(int(round(prefs.typing_sound_volume * 100)))
        self.sound_path_edit.setText(prefs.typing_sound_path)

    def collect_into(self, data: dict) -> None:
        data["typing_sound_enabled"] = self.sound_enabled_cb.isChecked()
        data["typing_sound_volume"] = self.sound_volume_slider.value() / 100.0
        data["typing_sound_path"] = self.sound_path_edit.text().strip() or DEFAULT_SOUND_PATH
