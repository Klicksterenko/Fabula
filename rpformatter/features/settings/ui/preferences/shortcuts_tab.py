from __future__ import annotations

from PySide6.QtWidgets import QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout

from rpformatter.shared.shortcuts.shortcuts import SHORTCUT_REGISTRY
from .base import PreferencesTab

_GROUP_LABELS = {
    "editor": "Редактор",
    "translator": "Переводчик",
    "characters": "Персонажи",
    "window": "Окно",
}


class ShortcutsTab(PreferencesTab):
    """Справочник горячих клавиш."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("Горячие клавиши")
        title.setObjectName("SectionTitle")
        hint = QLabel("Справочник сочетаний клавиш. Изменение комбинаций пока недоступно.")
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Действие", "Клавиши", "Группа"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)

        rows = sorted(
            SHORTCUT_REGISTRY.items(),
            key=lambda item: (item[1].group, item[1].description or item[0]),
        )
        self.table.setRowCount(len(rows))
        for row, (action_id, spec) in enumerate(rows):
            desc = spec.description or action_id.replace("_", " ").capitalize()
            keys = " / ".join(spec.sequences)
            group = _GROUP_LABELS.get(spec.group, spec.group)
            self.table.setItem(row, 0, QTableWidgetItem(desc))
            self.table.setItem(row, 1, QTableWidgetItem(keys))
            self.table.setItem(row, 2, QTableWidgetItem(group))

        layout.addWidget(self.table)

    def load_from(self, prefs) -> None:
        pass

    def collect_into(self, data: dict) -> None:
        pass
