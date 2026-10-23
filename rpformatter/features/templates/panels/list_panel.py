"""Левая панель попапа шаблонов: поиск, список, CRUD-кнопки."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.stores.templates_store import TemplatesStore


class TemplateListPanel(QWidget):
    """Список шаблонов с поиском и кнопками управления."""

    selection_changed = Signal(object)  # dict | None
    add_requested = Signal()
    edit_requested = Signal(object)  # dict

    def __init__(self, templates_store: TemplatesStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ListPanel")
        self._store = templates_store
        self._build_ui()
        self.refresh()

    # ---------------------------------------------------------- публичное

    def refresh(self, select_name: str | None = None) -> None:
        """Перестраивает список, сохраняя (или задавая) выделение."""
        self._apply_filter(self._search.text(), select_name)

    def current(self) -> dict | None:
        """Актуальный шаблон из стора (не из QVariant-кэша item'а)."""
        item = self._list.currentItem()
        if item is None:
            return None
        name = item.data(Qt.ItemDataRole.UserRole)
        return self._store.get(name) if name else None

    def select_by_name(self, name: str) -> None:
        for i in range(self._list.count()):
            if self._list.item(i).text() == name:
                self._list.setCurrentRow(i)
                return

    # ---------------------------------------------------------- UI

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Поиск шаблонов...")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(lambda: self._apply_filter(self._search.text()))
        layout.addWidget(self._search)

        self._list = QListWidget()
        self._list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self._list.setDragEnabled(True)
        self._list.setAcceptDrops(True)
        self._list.setDropIndicatorShown(True)
        self._list.itemSelectionChanged.connect(self._on_selection_changed)
        self._list.itemDoubleClicked.connect(self._on_double_click)
        self._list.model().rowsMoved.connect(self._on_rows_moved)
        layout.addWidget(self._list, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        for label, tip, handler in (
                ("+", "Создать шаблон (Ctrl+N)", self._add),
                ("✎", "Редактировать (F2)", self._edit),
                ("🗑", "Удалить (Del)", self._delete),
                ("▲", "Вверх", self._move_up),
                ("▼", "Вниз", self._move_down),
        ):
            btn = QPushButton(label)
            btn.setObjectName("ListControlButton")
            btn.setToolTip(tip)
            btn.setFixedSize(36, 32)
            btn.clicked.connect(handler)
            buttons.addWidget(btn)
        buttons.addStretch(1)
        layout.addLayout(buttons)

    # ---------------------------------------------------------- фильтр

    def _apply_filter(self, text: str = "", select_name: str | None = None) -> None:
        needle = (text or "").lower()
        target_name = select_name if select_name is not None else (self.current() or {}).get("name")

        self._list.blockSignals(True)
        self._list.clear()
        for tmpl in self._store.get_all():
            if needle and needle not in tmpl["name"].lower() and needle not in tmpl["text"].lower():
                continue
            item = QListWidgetItem(tmpl["name"])
            item.setData(Qt.ItemDataRole.UserRole, tmpl["name"])
            self._list.addItem(item)

        if target_name:
            self.select_by_name(target_name)
        if self._list.currentItem() is None and self._list.count() > 0:
            self._list.setCurrentRow(0)
        self._list.blockSignals(False)

        self._on_selection_changed()

    # ---------------------------------------------------------- обработчики

    def _on_selection_changed(self) -> None:
        self.selection_changed.emit(self.current())

    def _on_double_click(self, item: QListWidgetItem) -> None:
        name = item.data(Qt.ItemDataRole.UserRole)
        tmpl = self._store.get(name) if name else None
        if tmpl is not None:
            self.edit_requested.emit(tmpl)

    def _add(self) -> None:
        self.add_requested.emit()

    def _edit(self) -> None:
        tmpl = self.current()
        if tmpl is not None:
            self.edit_requested.emit(tmpl)

    def _delete(self) -> None:
        tmpl = self.current()
        if tmpl is None:
            return
        reply = QMessageBox.question(
            self, "Удалить шаблон", f"Удалить шаблон '{tmpl['name']}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._store.delete(tmpl["name"])
        self.refresh()

    def _move_up(self) -> None:
        tmpl = self.current()
        if tmpl is None:
            return
        self._store.move_up(tmpl["name"])
        self.refresh()

    def _move_down(self) -> None:
        tmpl = self.current()
        if tmpl is None:
            return
        self._store.move_down(tmpl["name"])
        self.refresh()

    def _on_rows_moved(self) -> None:
        new_order = [
            self._list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self._list.count())
        ]
        self._store.set_order(new_order)
