"""Секция сюжетных заметок внутри редактора сеттингов.

Вкладка с таблицей заметок: название и обрезанное описание.
Заметки хранятся в :attr:`SettingEntry.story_notes` и редактируются
через :class:`~rpformatter.features.settings.ui.dialogs.story_note_dialog.StoryNoteDialog`.

Как и :class:`~rpformatter.features.settings.ui.settings_manager.lore_section.LoreSection`,
секция не хранит данные сама — работает с переданным ``SettingEntry``
и эмитит :attr:`changed` при правках.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QMessageBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from rpformatter.core.stores.settings_prompts_store import SettingEntry
from rpformatter.features.settings.ui.dialogs.story_note_dialog import StoryNoteDialog
from rpformatter.shared.ui.helpers import icon_button, section_title, field_hint, shorten


class StorySection(QWidget):
    """Таблица сюжетных заметок и CRUD-кнопки под ней.

    Отличие от секции персонажей — две колонки вместо шести: только
    название и краткое описание. Описание обрезается до 80 символов,
    полный текст — в тултипе ячейки (с ограничением 4000 символов,
    чтобы Qt не тормозил на очень длинных заметках).
    """

    changed = Signal()
    """Эмитится после добавления, изменения или удаления заметки."""

    def __init__(self, parent=None):
        """Создаёт таблицу и панель кнопок.

        Args:
            parent: Родительский виджет.
        """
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
        """Переключает секцию на другого родителя-сеттинга.

        Args:
            entry: Сеттинг, чьи заметки показывать. ``None``, если
                ничего не выбрано — тогда таблица очищается,
                кнопки отключаются.
        """
        self._entry = entry
        self.refresh()
        enabled = entry is not None
        for w in (self._table, self._add_btn, self._edit_btn, self._del_btn):
            w.setEnabled(enabled)

    def refresh(self) -> None:
        """Перестраивает таблицу из текущего ``entry``.

        Название показывается как есть, описание обрезается через
        :func:`~rpformatter.shared.ui.helpers.shorten` до 80 символов.
        Полное описание — в тултипе, ограничено 4000 символами
        (защита от тормозов Qt на очень длинных подсказках).
        """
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
        """Возвращает индекс выделенной строки с проверкой границ.

        Returns:
            Индекс в :attr:`SettingEntry.story_notes` или ``-1``,
            если ничего не выбрано или индекс невалиден.
        """
        row = self._table.currentRow()
        if self._entry is None or row < 0 or row >= len(self._entry.story_notes):
            return -1
        return row

    def _on_add(self) -> None:
        """Открывает диалог создания заметки и добавляет её в сеттинг.

        Название должно быть уникальным — проверяется перед
        добавлением. Пустое название игнорируется (диалог такое
        не пропускает на своей стороне, но здесь есть защита).
        """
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
        """Открывает диалог редактирования выбранной заметки.

        Если название изменилось, проверяется уникальность нового.
        Если название то же — проверка пропускается, иначе
        редактирование содержимого ложно падало бы на свою же
        запись.
        """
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
        """Удаляет выбранную заметку после подтверждения."""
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
