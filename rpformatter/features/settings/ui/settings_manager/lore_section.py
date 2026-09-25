from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QMessageBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from rpformatter.shared.ui.helpers import icon_button, section_title, field_hint, shorten, gender_label

from rpformatter.core.stores.settings_prompts_store import SettingEntry
from rpformatter.features.settings.ui.dialogs.lore_character_dialog import LoreCharacterDialog


class LoreSection(QWidget):
    """Таблица персонажей лорбука и CRUD-кнопки под ней."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._entry: SettingEntry | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        layout.addWidget(section_title("Персонажи лорбука"))
        layout.addWidget(field_hint(
            "Управляемые персонажи попадают в панель слева и имеют одежду. "
            "Остальные — просто записи в лорбуке."
        ))

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["Имя", "Фамилия", "Дата рождения", "Пол", "Управляемый", "Заметки"]
        )
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(28)
        self._table.doubleClicked.connect(self._on_edit)

        header = self._table.horizontalHeader()
        for i in range(5):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(0, 140)
        self._table.setColumnWidth(1, 140)
        self._table.setColumnWidth(2, 110)
        self._table.setColumnWidth(3, 90)
        self._table.setColumnWidth(4, 100)
        layout.addWidget(self._table, stretch=1)

        tools = QHBoxLayout()
        tools.setSpacing(6)
        self._add_btn = icon_button("fa5s.user-plus", "Добавить персонажа", self._on_add)
        self._edit_btn = icon_button("fa5s.pen", "Редактировать", self._on_edit)
        self._del_btn = icon_button("fa5s.trash-alt", "Удалить", self._on_delete, danger=True)
        for btn in (self._add_btn, self._edit_btn, self._del_btn):
            tools.addWidget(btn)
        tools.addStretch(1)
        layout.addLayout(tools)

    def set_entry(self, entry: SettingEntry | None) -> None:
        self._entry = entry
        self.refresh()
        enabled = entry is not None
        for w in (self._table, self._add_btn, self._edit_btn, self._del_btn):
            w.setEnabled(enabled)

    def refresh(self) -> None:
        if self._entry is None:
            self._table.setRowCount(0)
            return
        characters = self._entry.lore_characters
        self._table.setRowCount(len(characters))
        for row, c in enumerate(characters):
            self._table.setItem(row, 0, QTableWidgetItem(c.first_name))
            self._table.setItem(row, 1, QTableWidgetItem(c.last_name))
            self._table.setItem(row, 2, QTableWidgetItem(c.birth_date or "—"))
            self._table.setItem(row, 3, QTableWidgetItem(gender_label(c.gender)))

            pc_item = QTableWidgetItem("✓" if c.is_player_character else "")
            pc_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, 4, pc_item)

            notes_item = QTableWidgetItem(shorten(c.notes, 60))
            notes_item.setToolTip(c.notes)
            self._table.setItem(row, 5, notes_item)

    # ---------------------------------------------------------- CRUD

    def _current_row(self) -> int:
        row = self._table.currentRow()
        if self._entry is None or row < 0 or row >= len(self._entry.lore_characters):
            return -1
        return row

    def _on_add(self) -> None:
        if self._entry is None:
            return
        dlg = LoreCharacterDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        character = dlg.get_character()
        if not character.full_name:
            return
        if self._entry.find_character(character.full_name) is not None:
            QMessageBox.warning(self, "Персонаж", "Персонаж с таким именем уже есть в лорбуке.")
            return
        self._entry.lore_characters.append(character)
        self.refresh()
        self.changed.emit()

    def _on_edit(self) -> None:
        row = self._current_row()
        if row < 0:
            QMessageBox.information(self, "Персонаж", "Выберите персонажа в таблице.")
            return
        old = self._entry.lore_characters[row]
        old_name = old.full_name

        dlg = LoreCharacterDialog(old, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new = dlg.get_character()
        if new.full_name != old_name and self._entry.find_character(new.full_name) is not None:
            QMessageBox.warning(self, "Персонаж", "Персонаж с таким именем уже есть.")
            return
        self._entry.lore_characters[row] = new
        self.refresh()
        self.changed.emit()

    def _on_delete(self) -> None:
        row = self._current_row()
        if row < 0:
            QMessageBox.information(self, "Персонаж", "Выберите персонажа в таблице.")
            return
        c = self._entry.lore_characters[row]
        reply = QMessageBox.question(
            self,
            "Удалить персонажа",
            f"Удалить «{c.full_name}» из лорбука?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        del self._entry.lore_characters[row]
        self.refresh()
        self.changed.emit()
