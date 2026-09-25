from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QMessageBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from rpformatter.shared.ui.helpers import icon_button, section_title, field_hint, shorten

from rpformatter.core.stores.settings_prompts_store import SettingEntry
from rpformatter.features.settings.ui.dialogs.story_note_dialog import StoryNoteDialog


class StorySection(QWidget):
    """Таблица сюжетных заметок и CRUD-кнопки под ней."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._entry: SettingEntry | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        layout.addWidget(section_title("Сюжетные заметки"))
        layout.addWidget(field_hint(
            "Отдельные записи по лору и сюжету: заклинания, артефакты, места, фракции. "
            "Каждая заметка имеет название и многострочный текст."
        ))

        self._table = QTableWidget(0, 2)
        self._table.setHorizontalHeaderLabels(["Название", "Краткое описание"])
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(28)
        self._table.doubleClicked.connect(self._on_edit)

        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(0, 240)
        layout.addWidget(self._table, stretch=1)

        tools = QHBoxLayout()
        tools.setSpacing(6)
        self._add_btn = icon_button("fa5s.plus", "Добавить заметку", self._on_add)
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
        notes = self._entry.story_notes
        self._table.setRowCount(len(notes))
        for row, n in enumerate(notes):
            self._table.setItem(row, 0, QTableWidgetItem(n.title))
            body_item = QTableWidgetItem(shorten(n.body, 80))
            body_item.setToolTip(n.body[:4000])
            self._table.setItem(row, 1, body_item)

    # ---------------------------------------------------------- CRUD

    def _current_row(self) -> int:
        row = self._table.currentRow()
        if self._entry is None or row < 0 or row >= len(self._entry.story_notes):
            return -1
        return row

    def _on_add(self) -> None:
        if self._entry is None:
            return
        dlg = StoryNoteDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        note = dlg.get_note()
        if not note.title:
            return
        if any(n.title == note.title for n in self._entry.story_notes):
            QMessageBox.warning(self, "Заметка", "Заметка с таким названием уже есть.")
            return
        self._entry.story_notes.append(note)
        self.refresh()
        self.changed.emit()

    def _on_edit(self) -> None:
        row = self._current_row()
        if row < 0:
            QMessageBox.information(self, "Заметка", "Выберите заметку в таблице.")
            return
        old = self._entry.story_notes[row]
        dlg = StoryNoteDialog(old, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new = dlg.get_note()
        if new.title != old.title and any(n.title == new.title for n in self._entry.story_notes):
            QMessageBox.warning(self, "Заметка", "Заметка с таким названием уже есть.")
            return
        self._entry.story_notes[row] = new
        self.refresh()
        self.changed.emit()

    def _on_delete(self) -> None:
        row = self._current_row()
        if row < 0:
            QMessageBox.information(self, "Заметка", "Выберите заметку в таблице.")
            return
        n = self._entry.story_notes[row]
        reply = QMessageBox.question(
            self,
            "Удалить заметку",
            f"Удалить «{n.title or 'без названия'}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        del self._entry.story_notes[row]
        self.refresh()
        self.changed.emit()
