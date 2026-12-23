"""Секция персонажей лорбука внутри редактора сеттингов.

Вкладка с таблицей персонажей: имя, фамилия, дата рождения, пол,
флаг управляемого, аватар, заметки. Кнопки добавления, редактирования и
удаления — под таблицей. Данные берутся из
:class:`~rpformatter.core.stores.settings_prompts_store.SettingEntry`,
который передаётся через :meth:`LoreSection.set_entry`.

Секция не хранит собственный список: любое изменение идёт напрямую
в ``SettingEntry``, принадлежащий родительскому виджету. Сигнал
:attr:`LoreSection.changed` сообщает родителю, что нужно пометить
сеттинг как «изменённый».
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QMessageBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from rpformatter.core.stores.settings_prompts_store import SettingEntry
from rpformatter.features.settings.ui.dialogs.lore_character_dialog import LoreCharacterDialog
from rpformatter.shared.ui.helpers import icon_button, section_title, field_hint, shorten, gender_label


class LoreSection(QWidget):
    """Таблица персонажей лорбука и CRUD-кнопки под ней."""

    changed = Signal()
    """Эмитится после добавления, изменения или удаления персонажа."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._entry: SettingEntry | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        layout.addWidget(section_title("Персонажи лорбука"))
        layout.addWidget(field_hint(
            "Управляемые персонажи попадают в панель слева и имеют одежду. "
            "Остальные — просто записи в лорбуке. Аватар отображается в чате DeepSeek."
        ))

        # 8 колонок: Имя, Фамилия, Псевдонимы, Дата, Пол, Управляемый, Аватар, Заметки
        self._table = QTableWidget(0, 8)
        self._table.setHorizontalHeaderLabels(
            ["Имя", "Фамилия", "Псевдонимы", "Дата рождения", "Пол", "Управляемый", "Аватар", "Заметки"]
        )
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(28)
        self._table.doubleClicked.connect(self._on_edit)

        header = self._table.horizontalHeader()
        for i in range(7):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(0, 150)  # Имя
        self._table.setColumnWidth(1, 150)  # Фамилия
        self._table.setColumnWidth(2, 180)  # Псевдонимы
        self._table.setColumnWidth(3, 120)  # Дата
        self._table.setColumnWidth(4, 100)  # Пол
        self._table.setColumnWidth(5, 100)  # Управляемый
        self._table.setColumnWidth(6, 50)  # Аватар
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
        """Переключает секцию на другого родителя-сеттинга."""
        self._entry = entry
        self.refresh()
        enabled = entry is not None
        for w in (self._table, self._add_btn, self._edit_btn, self._del_btn):
            w.setEnabled(enabled)

    def refresh(self) -> None:
        """Перестраивает таблицу из текущего ``entry``."""
        if self._entry is None:
            self._table.setRowCount(0)
            return
        characters = self._entry.lore_characters
        self._table.setRowCount(len(characters))
        for row, c in enumerate(characters):
            self._table.setItem(row, 0, QTableWidgetItem(c.first_name))
            self._table.setItem(row, 1, QTableWidgetItem(c.last_name))

            aliases_text = ", ".join(c.aliases)
            aliases_item = QTableWidgetItem(shorten(aliases_text, 60))
            if aliases_text:
                aliases_item.setToolTip(aliases_text)
            self._table.setItem(row, 2, aliases_item)

            self._table.setItem(row, 3, QTableWidgetItem(c.birth_date or "—"))
            self._table.setItem(row, 4, QTableWidgetItem(gender_label(c.gender)))

            pc_item = QTableWidgetItem("✓" if c.is_player_character else "")
            pc_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, 5, pc_item)

            avatar_item = QTableWidgetItem("🖼️" if getattr(c, 'avatar_url', '') else "")
            avatar_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if getattr(c, 'avatar_url', ''):
                avatar_item.setToolTip(c.avatar_url)
            self._table.setItem(row, 6, avatar_item)

            notes_item = QTableWidgetItem(shorten(c.notes, 60))
            notes_item.setToolTip(c.notes)
            self._table.setItem(row, 7, notes_item)

    # ---------------------------------------------------------- CRUD

    def _current_row(self) -> int:
        """Возвращает индекс выделенной строки с проверкой границ."""
        row = self._table.currentRow()
        if self._entry is None or row < 0 or row >= len(self._entry.lore_characters):
            return -1
        return row

    def _find_conflict(
            self, target_names: list[str], exclude: "LoreCharacter | None" = None
    ) -> str | None:
        """Ищет персонажа, чьё имя или псевдоним пересекается с ``target_names``.

        Args:
            target_names: Проверяемые имена (полное имя + псевдонимы).
            exclude: Персонаж, которого нужно игнорировать — нужен при
                редактировании, чтобы «я сам себе не конфликтую».

        Returns:
            Полное имя конфликтующего персонажа или ``None``.
        """
        for c in self._entry.lore_characters:
            if c is exclude:
                continue
            for target in target_names:
                if c.matches(target):
                    return c.full_name
        return None

    def _on_add(self) -> None:
        """Открывает диалог создания персонажа и добавляет его в лорбук."""
        if self._entry is None:
            return
        dlg = LoreCharacterDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        character = dlg.get_character()
        if not character.full_name:
            return

        conflict = self._find_conflict(character.all_names())
        if conflict:
            QMessageBox.warning(
                self,
                "Персонаж",
                f"Одно из имён или псевдонимов уже занято персонажем «{conflict}».",
            )
            return

        self._entry.lore_characters.append(character)
        self.refresh()
        self.changed.emit()

    def _on_edit(self) -> None:
        """Открывает диалог редактирования выбранного персонажа."""
        row = self._current_row()
        if row < 0:
            QMessageBox.information(self, "Персонаж", "Выберите персонажа в таблице.")
            return
        old = self._entry.lore_characters[row]

        dlg = LoreCharacterDialog(old, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new = dlg.get_character()
        if not new.full_name:
            return

        conflict = self._find_conflict(new.all_names(), exclude=old)
        if conflict:
            QMessageBox.warning(
                self,
                "Персонаж",
                f"Одно из имён или псевдонимов уже занято персонажем «{conflict}».",
            )
            return

        self._entry.lore_characters[row] = new
        self.refresh()
        self.changed.emit()

    def _on_delete(self) -> None:
        """Удаляет выбранного персонажа после подтверждения."""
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
