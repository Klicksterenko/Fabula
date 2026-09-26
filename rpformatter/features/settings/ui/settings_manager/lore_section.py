"""Секция персонажей лорбука внутри редактора сеттингов.

Вкладка с таблицей персонажей: имя, фамилия, дата рождения, пол,
флаг управляемого, заметки. Кнопки добавления, редактирования и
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
    """Таблица персонажей лорбука и CRUD-кнопки под ней.

    Секция не является источником истины — она только отображает
    содержимое :class:`SettingEntry` и открывает диалог для правок.
    Все изменения сразу идут в переданный объект, а сигнал
    :attr:`changed` позволяет родителю отследить модификацию.
    """

    changed = Signal()
    """Эмитится после добавления, изменения или удаления персонажа.

    Аргумент не передаётся: родительский виджет и так знает, какой
    сеттинг редактируется — он его и передал.
    """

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
        """Переключает секцию на другого родителя-сеттинга.

        Если ``entry`` равен ``None`` — таблица очищается, все кнопки
        отключаются. Это состояние при отсутствии выбранного сеттинга
        в списке слева.

        Args:
            entry: Сеттинг, чьих персонажей показывать. ``None``,
                если ничего не выбрано.
        """
        self._entry = entry
        self.refresh()
        enabled = entry is not None
        for w in (self._table, self._add_btn, self._edit_btn, self._del_btn):
            w.setEnabled(enabled)

    def refresh(self) -> None:
        """Перестраивает таблицу из текущего ``entry``.

        Столбец «Управляемый» показывает галочку для персонажей с
        флагом ``is_player_character``. Заметки обрезаются до 60
        символов, полный текст — в тултипе ячейки.

        Если ``entry`` равен ``None`` — таблица пустая.
        """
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
        """Возвращает индекс выделенной строки с проверкой границ.

        Returns:
            Индекс в :attr:`SettingEntry.lore_characters` или ``-1``,
            если ничего не выбрано или индекс невалиден.
        """
        row = self._table.currentRow()
        if self._entry is None or row < 0 or row >= len(self._entry.lore_characters):
            return -1
        return row

    def _on_add(self) -> None:
        """Открывает диалог создания персонажа и добавляет его в лорбук.

        Имя персонажа должно быть уникальным — это проверяется перед
        добавлением. Если пользователь оставил пустые имя и фамилию,
        персонаж не создаётся, хотя диалог и закрылся с кодом Accepted
        (см. :meth:`LoreCharacterDialog._on_accept`).
        """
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
        """Открывает диалог редактирования выбранного персонажа.

        Если пользователь переименовал персонажа, проверяется
        уникальность нового имени. Старое имя в проверке не участвует
        — иначе редактирование без смены имени ложно падало бы.
        """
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
        """Удаляет выбранного персонажа после подтверждения.

        Удаление идёт напрямую из списка :attr:`SettingEntry.lore_characters` —
        объект персонажа стирается безвозвратно. Обвес персонажа в
        :class:`~rpformatter.core.stores.characters_store.CharactersStore`
        остаётся нетронутым.
        """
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
