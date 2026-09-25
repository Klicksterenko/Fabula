from __future__ import annotations

import qtawesome as qta
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme import (
    EDITOR_QSS,
    apply_panel_ui_fonts,
)
from rpformatter.features.editor.ui.widgets.output_editor import OutputEditor


class EditorPanel(QWidget):
    """Отдельная панель редактора (с заголовком, выбором промпта и OutputEditor)"""

    def __init__(
        self,
        output_editor: OutputEditor,
        settings_titles: list,
        current_prompt_key: str,
        on_prompt_changed_callback,
        on_manage_settings_callback=None,
        parent=None,
    ):
        super().__init__(parent)

        self.output_editor = output_editor
        self.settings_titles = settings_titles
        self.current_prompt_key = current_prompt_key
        self.on_prompt_changed_callback = on_prompt_changed_callback
        self.on_manage_settings_callback = on_manage_settings_callback

        self.setObjectName("rp_main_panel")
        self.setStyleSheet(EDITOR_QSS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)

        lbl_editor = QLabel("Редактор")
        lbl_editor.setObjectName("rp_editor_title")
        lbl_editor.setStyleSheet(EDITOR_QSS)
        header_row.addWidget(lbl_editor)
        header_row.addStretch(1)

        self.manage_settings_btn = QPushButton()
        self.manage_settings_btn.setIcon(qta.icon("fa5s.cog", color="#d4d4d4"))
        self.manage_settings_btn.setIconSize(QSize(16, 16))
        self.manage_settings_btn.setToolTip("Настройки приложения")
        self.manage_settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.manage_settings_btn.setFixedSize(34, 30)
        if on_manage_settings_callback:
            self.manage_settings_btn.clicked.connect(on_manage_settings_callback)
        else:
            self.manage_settings_btn.setEnabled(False)
        header_row.addWidget(self.manage_settings_btn)

        layout.addLayout(header_row)

        prompt_row = QHBoxLayout()
        prompt_row.setSpacing(8)

        self.prompt_combo = QComboBox()
        self.prompt_combo.addItems(self.settings_titles)
        self.prompt_combo.currentTextChanged.connect(self._on_prompt_changed)
        self.prompt_combo.setToolTip("Активный сценарий")
        prompt_row.addWidget(self.prompt_combo, stretch=1)

        layout.addLayout(prompt_row)

        self.prompt_combo.blockSignals(True)
        self.prompt_combo.setCurrentText(self.current_prompt_key)
        self.prompt_combo.blockSignals(False)

        layout.addWidget(self.output_editor, stretch=1)
        apply_panel_ui_fonts(self)

    def _on_prompt_changed(self, new_key: str):
        if new_key in self.settings_titles and self.on_prompt_changed_callback:
            self.current_prompt_key = new_key
            self.on_prompt_changed_callback(new_key)

    def set_current_prompt(self, key: str):
        """Внешний вызов для смены промпта"""
        if key in self.settings_titles:
            self.current_prompt_key = key
            self.prompt_combo.blockSignals(True)
            self.prompt_combo.setCurrentText(key)
            self.prompt_combo.blockSignals(False)

    def refresh_settings_titles(self, settings_titles: list, *, select_key: str | None = None) -> None:
        """Обновляет список сеттингов в комбобоксе."""
        self.settings_titles = settings_titles
        current = select_key or self.prompt_combo.currentText()
        self.prompt_combo.blockSignals(True)
        self.prompt_combo.clear()
        if settings_titles:
            self.prompt_combo.addItems(settings_titles)
            if current in settings_titles:
                self.prompt_combo.setCurrentText(current)
                self.current_prompt_key = current
            else:
                first = next(iter(settings_titles))
                self.prompt_combo.setCurrentText(first)
                self.current_prompt_key = first
        self.prompt_combo.blockSignals(False)
