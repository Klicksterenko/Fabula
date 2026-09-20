from __future__ import annotations

import qtawesome as qta

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.models.characters_store import CharactersStore
from rpformatter.gui.widgets.output_editor.shortcuts import ShortcutCenter
from rpformatter.gui.theme import (
    CHARACTERS_QSS,
    EDITOR_QSS,
    FONT_PT_BODY,
    SPLITTER_QSS,
    apply_panel_ui_fonts,
    ui_font,
)
from rpformatter.gui.widgets.current_character_info_panel import CurrentCharacterInfoPanel


class CharactersPanel(QWidget):
    """Панель управления списком персонажей + вертикальный сплиттер."""

    character_selected = Signal(str)
    characters_updated = Signal()

    def __init__(
        self,
        characters_store: CharactersStore,
        parent: QWidget | None = None,
        shortcut_center: ShortcutCenter | None = None,
    ):
        super().__init__(parent)
        self._store = characters_store
        self._shortcut_center = shortcut_center
        self._current_prompt_key = ""
        self._characters: list[str] = []
        self._current_character = ""

        self.setObjectName("rp_sidebar")
        self.setStyleSheet(CHARACTERS_QSS)
        self.setMinimumWidth(280)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(0)

        # Вертикальный сплиттер
        self._splitter = QSplitter(Qt.Orientation.Vertical)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setStyleSheet(SPLITTER_QSS)
        layout.addWidget(self._splitter, stretch=1)

        # Верхняя часть — информация о персонаже (теперь растягивается)
        self.details_panel = CurrentCharacterInfoPanel(self._store)
        self.details_panel.details_updated.connect(self._on_details_updated)
        self._splitter.addWidget(self.details_panel)

        # Нижняя часть — список персонажей
        list_container = QWidget()
        list_layout = QVBoxLayout(list_container)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(8)

        lbl_chars = QLabel("Список персонажей")
        lbl_chars.setObjectName("rp_sidebar_section")
        lbl_chars.setStyleSheet(CHARACTERS_QSS)
        list_layout.addWidget(lbl_chars)

        self.char_list = QListWidget()
        self.char_list.setObjectName("rp_char_list")
        self.char_list.setStyleSheet(CHARACTERS_QSS)
        self.char_list.setMinimumHeight(160)
        self.char_list.setDragEnabled(True)
        self.char_list.setAcceptDrops(True)
        self.char_list.setDropIndicatorShown(True)
        self.char_list.setDragDropMode(QAbstractItemView.InternalMove)

        self.char_list.currentItemChanged.connect(self._on_current_item_changed)
        self.char_list.itemDoubleClicked.connect(self._rename_current)
        self.char_list.model().rowsMoved.connect(self._on_rows_moved)

        list_layout.addWidget(self.char_list, stretch=1)

        # Тулы
        self._toolbar = QWidget()
        self._toolbar.setObjectName("rp_editor_toolbar")
        self._toolbar.setStyleSheet(EDITOR_QSS)
        toolbar_inner = QHBoxLayout(self._toolbar)
        toolbar_inner.setContentsMargins(0, 10, 0, 10)
        toolbar_inner.setSpacing(12)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)

        self.add_btn = QPushButton()
        self.add_btn.setIcon(qta.icon("fa5s.plus", color="#d4d4d4"))
        self.add_btn.setIconSize(QSize(16, 16))
        self.add_btn.setObjectName("rp_sidebar_btn")
        self.add_btn.clicked.connect(self._add_character)
        self.add_btn.setToolTip("Добавить персонажа")

        self.rename_btn = QPushButton()
        self.rename_btn.setIcon(qta.icon("fa5s.pen", color="#d4d4d4"))
        self.rename_btn.setIconSize(QSize(16, 16))
        self.rename_btn.setObjectName("rp_sidebar_btn")
        self.rename_btn.clicked.connect(self._rename_current)
        self.rename_btn.setToolTip("Переименовать")

        self.delete_btn = QPushButton()
        self.delete_btn.setIcon(qta.icon("fa5s.trash-alt", color="#d4d4d4"))
        self.delete_btn.setIconSize(QSize(16, 16))
        self.delete_btn.setObjectName("rp_sidebar_btn")
        self.delete_btn.clicked.connect(self._delete_character)
        self.delete_btn.setToolTip("Удалить персонажа")

        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.rename_btn)
        btn_layout.addWidget(self.delete_btn)

        toolbar_inner.addLayout(btn_layout)
        toolbar_inner.addStretch(1)

        list_layout.addWidget(self._toolbar)

        self._splitter.addWidget(list_container)

        # Растягиваем верхнюю панель (инфо) и нижнюю (список)
        self._splitter.setStretchFactor(0, 2)   # инфо-панель теперь растягивается
        self._splitter.setStretchFactor(1, 3)   # список занимает больше места

        self._bind_shortcuts()
        apply_panel_ui_fonts(self)
        self.char_list.setFont(ui_font(FONT_PT_BODY))

    def set_prompt_key(self, prompt_key: str) -> None:
        if self._current_prompt_key == prompt_key:
            return
        self._current_prompt_key = prompt_key
        self._refresh()

    def _refresh(self) -> None:
        self._store.refresh_current_if_missing(self._current_prompt_key)
        snapshot = self._store.get_snapshot(self._current_prompt_key)
        self._characters = snapshot.characters
        self._current_character = snapshot.current_character or self._characters[0] if len(self._characters) > 0 else None

        role = Qt.ItemDataRole.UserRole
        self.char_list.blockSignals(True)
        self.char_list.clear()

        for i, name in enumerate(self._characters):
            item = QListWidgetItem(f"{i+1}. {name}")
            item.setData(role, name)
            self.char_list.addItem(item)

        if self._current_character and self._current_character in self._characters:
            for row in range(self.char_list.count()):
                it = self.char_list.item(row)
                if it and it.data(role) == self._current_character:
                    self.char_list.setCurrentItem(it)
                    break
        elif self._characters:
            self._current_character = self._characters[0]
            self.char_list.setCurrentRow(0)
        else:
            self._current_character = ""

        self.char_list.blockSignals(False)

        self.details_panel.set_character(self._current_prompt_key, self._current_character)
        self.characters_updated.emit()

    def _on_current_item_changed(self, current: QListWidgetItem | None) -> None:
        if current is None:
            return
        name = self._character_name_from_item(current)
        if name == self._current_character:
            return
        self._current_character = name
        self._store.set_current_character(self._current_prompt_key, name)
        self.character_selected.emit(name)
        self.details_panel.set_character(self._current_prompt_key, name)

    def _character_name_from_item(self, item: QListWidgetItem) -> str:
        role = Qt.ItemDataRole.UserRole
        name = item.data(role)
        if isinstance(name, str) and name:
            return name
        return item.text()

    def _add_character(self) -> None:
        name, ok = QInputDialog.getText(self, "Новый персонаж", "Имя:")
        if not ok or not (name := name.strip()):
            return
        if name in self._characters:
            QMessageBox.warning(self, "Персонаж", "Такое имя уже есть в списке.")
            return
        self._store.add_character(self._current_prompt_key, name)
        self._refresh()

    def _rename_current(self) -> None:
        item = self.char_list.currentItem()
        if not item:
            QMessageBox.information(self, "Переименовать", "Выберите персонажа в списке.")
            return
        old = self._character_name_from_item(item)
        new, ok = QInputDialog.getText(self, "Переименовать", "Новое имя:", text=old)
        if not ok or not (new := new.strip()) or new == old:
            return
        if new in self._characters and new != old:
            QMessageBox.warning(self, "Персонаж", "Такое имя уже есть в списке.")
            return
        self._store.rename_character(self._current_prompt_key, old, new)
        self._refresh()

    def _delete_character(self) -> None:
        row = self.char_list.currentRow()
        if row < 0:
            QMessageBox.information(self, "Удалить", "Выберите персонажа в списке.")
            return
        name = self._characters[row]
        reply = QMessageBox.question(
            self,
            "Удалить персонажа",
            f"Удалить «{name}» из списка?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._store.delete_character(self._current_prompt_key, name)
        self._refresh()

    def _bind_shortcuts(self) -> None:
        if self._shortcut_center is None:
            self._shortcut_center = ShortcutCenter()
        callbacks = {
            f"character_{n}": (lambda idx=n: self._select_by_index(idx))
            for n in range(1, 10)
        }
        self._shortcut_center.bind_group("characters", self, callbacks)

    def _select_by_index(self, one_based: int) -> None:
        idx = one_based - 1
        if 0 <= idx < self.char_list.count():
            self.char_list.setCurrentRow(idx)

    def get_current_character(self) -> str:
        return self._current_character

    def _on_rows_moved(self):
        new_order = []
        for i in range(self.char_list.count()):
            item = self.char_list.item(i)
            name = self._character_name_from_item(item)
            new_order.append(name)

        if new_order != self._characters:
            self._store.reorder_characters(self._current_prompt_key, new_order)
            self._characters = new_order
            self._update_item_numbers()

    def _update_item_numbers(self):
        role = Qt.ItemDataRole.UserRole
        current_name = self._current_character
        self.char_list.blockSignals(True)
        for i in range(self.char_list.count()):
            item = self.char_list.item(i)
            name = item.data(role)
            item.setText(f"{i+1}. {name}")
        if current_name:
            for i in range(self.char_list.count()):
                if self.char_list.item(i).data(role) == current_name:
                    self.char_list.setCurrentRow(i)
                    break
        self.char_list.blockSignals(False)

    def _on_details_updated(self) -> None:
        self.characters_updated.emit()