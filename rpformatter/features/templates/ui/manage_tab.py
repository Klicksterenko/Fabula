from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.stores.templates_store import TemplatesStore
from rpformatter.features.editor.ui.dialogs.template_edit_dialog import TemplateEditDialog


class ManageTemplatesTab(QWidget):
    """Вкладка управления шаблонами: список, CRUD, сортировка."""

    changed = Signal()

    def __init__(self, templates_store: TemplatesStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = templates_store
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        self._list = QListWidget()
        self._list.setDragEnabled(True)
        self._list.setAcceptDrops(True)
        self._list.setDropIndicatorShown(True)
        self._list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self._list.model().rowsMoved.connect(self._on_rows_moved)
        layout.addWidget(self._list)

        buttons = QHBoxLayout()
        for label, handler in (
                ("Добавить", self._add),
                ("Редактировать", self._edit),
                ("Удалить", self._delete),
                ("Вверх", self._move_up),
                ("Вниз", self._move_down),
        ):
            btn = QPushButton(label)
            btn.clicked.connect(handler)
            buttons.addWidget(btn)
        buttons.addStretch(1)
        layout.addLayout(buttons)

    # ---------------------------------------------------------- публичное

    def refresh(self) -> None:
        self._list.clear()
        for tmpl in self._store.get_all():
            item = QListWidgetItem(tmpl["name"])
            item.setData(Qt.ItemDataRole.UserRole, tmpl)
            self._list.addItem(item)

    # ---------------------------------------------------------- CRUD

    def _current(self) -> tuple[int, dict | None]:
        item = self._list.currentItem()
        if item is None:
            return -1, None
        return self._list.row(item), item.data(Qt.ItemDataRole.UserRole)

    def _add(self) -> None:
        dlg = TemplateEditDialog(parent=self)
        if not dlg.exec():
            return
        name, text = dlg.get_data()
        if not name:
            QMessageBox.warning(self, "Ошибка", "Название не может быть пустым.")
            return
        if not self._store.add(name, text):
            QMessageBox.warning(self, "Ошибка", f"Шаблон с именем '{name}' уже существует.")
            return
        self.refresh()
        self.changed.emit()

    def _edit(self) -> None:
        _, tmpl = self._current()
        if tmpl is None:
            QMessageBox.information(self, "Редактирование", "Выберите шаблон.")
            return

        old_name = tmpl["name"]
        dlg = TemplateEditDialog(old_name, tmpl["text"], parent=self)
        if not dlg.exec():
            return
        new_name, new_text = dlg.get_data()
        if not new_name:
            QMessageBox.warning(self, "Ошибка", "Название не может быть пустым.")
            return
        if not self._store.update(old_name, new_name, new_text):
            QMessageBox.warning(
                self,
                "Ошибка",
                f"Не удалось обновить шаблон. Возможно, имя '{new_name}' уже занято.",
            )
            return
        self.refresh()
        self.changed.emit()

    def _delete(self) -> None:
        _, tmpl = self._current()
        if tmpl is None:
            QMessageBox.information(self, "Удаление", "Выберите шаблон.")
            return
        reply = QMessageBox.question(
            self,
            "Удалить шаблон",
            f"Удалить шаблон '{tmpl['name']}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._store.delete(tmpl["name"])
        self.refresh()
        self.changed.emit()

    def _move_up(self) -> None:
        idx, tmpl = self._current()
        if idx <= 0 or tmpl is None:
            return
        self._store.move_up(tmpl["name"])
        self.refresh()
        self._list.setCurrentRow(idx - 1)
        self.changed.emit()

    def _move_down(self) -> None:
        idx, tmpl = self._current()
        if tmpl is None or idx >= self._list.count() - 1:
            return
        self._store.move_down(tmpl["name"])
        self.refresh()
        self._list.setCurrentRow(idx + 1)
        self.changed.emit()

    def _on_rows_moved(self) -> None:
        new_order = [
            self._list.item(i).data(Qt.ItemDataRole.UserRole)["name"]
            for i in range(self._list.count())
        ]
        self._store.set_order(new_order)
        self.changed.emit()
