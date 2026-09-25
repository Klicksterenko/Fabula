from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)

from rpformatter.core.stores.app_preferences_store import AppPreferences
from rpformatter.core.typography import TYPOGRAPHY_RULE_LABELS, TypographyOptions
from .base import PreferencesTab

_RULE_GROUPS: dict[str, list[str]] = {
    "Базовая очистка": [
        "normalize_line_endings",
        "trim_trailing_spaces",
        "collapse_spaces",
        "trim_spaces_before_newline",
        "collapse_blank_lines",
    ],
    "Знаки препинания": [
        "remove_space_before_punctuation",
        "add_space_after_punctuation",
        "ellipsis_from_dots",
        "collapse_ellipsis",
        "merge_dot_ellipsis",
        "ellipsis_spacing",
    ],
    "Тире и кавычки": [
        "dash_paragraph_start",
        "hyphen_to_em_dash",
        "nested_quotes",
        "guillemet_spacing",
    ],
    "Скобки и оформление": [
        "space_before_parenthesis",
        "trim_inside_parentheses",
        "trim_before_closing_parenthesis",
        "space_after_closing_parenthesis",
        "exclamation_before_dash",
        "asterisk_spacing",
    ],
}


class TypographyTab(PreferencesTab):
    """Правила типографики, применяемые при сборке текста."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("Правила типографики")
        title.setObjectName("SectionTitle")
        hint = QLabel(
            "Каждое правило применяется при сборке текста (Ctrl+Enter), если включена типографика."
        )
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        self.typography_cb = QCheckBox("Применять типографику при сборке")
        self.typography_cb.toggled.connect(self._emit_changed)
        layout.addWidget(self.typography_cb)

        tools = QHBoxLayout()
        enable_all_btn = QPushButton("Включить все правила")
        enable_all_btn.clicked.connect(lambda: self._set_all(True))
        disable_all_btn = QPushButton("Выключить все правила")
        disable_all_btn.clicked.connect(lambda: self._set_all(False))
        tools.addWidget(enable_all_btn)
        tools.addWidget(disable_all_btn)
        tools.addStretch(1)
        layout.addLayout(tools)

        self._checkboxes: dict[str, QCheckBox] = {}
        for group_title, rule_keys in _RULE_GROUPS.items():
            box = QGroupBox(group_title)
            box_layout = QVBoxLayout(box)
            for key in rule_keys:
                cb = QCheckBox(TYPOGRAPHY_RULE_LABELS[key])
                cb.toggled.connect(self._emit_changed)
                box_layout.addWidget(cb)
                self._checkboxes[key] = cb
            layout.addWidget(box)

        layout.addStretch(1)

    def _emit_changed(self, *_):
        self.changed.emit()

    def _set_all(self, enabled: bool) -> None:
        for cb in self._checkboxes.values():
            cb.setChecked(enabled)
        self.changed.emit()

    def load_from(self, prefs: AppPreferences) -> None:
        self.typography_cb.setChecked(prefs.typography_on_build)
        for key, cb in self._checkboxes.items():
            cb.setChecked(getattr(prefs.typography, key))

    def collect_into(self, data: dict) -> None:
        data["typography_on_build"] = self.typography_cb.isChecked()
        data["typography"] = TypographyOptions(
            **{key: cb.isChecked() for key, cb in self._checkboxes.items()}
        )
