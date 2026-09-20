from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from rpformatter.core.models.tab_drafts_store import TabDraft, TabDraftsStore


class TabPickerDialog(QDialog):
    def __init__(self, tabs_store: TabDraftsStore, parent=None):
        super().__init__(parent)
        self.tabs_store = tabs_store
        self.selected_tab_id = ""

        self.setWindowTitle("Открыть вкладку")
        self.setMinimumWidth(520)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        layout.addWidget(QLabel("Поиск по названию и тексту"))

        self.search = QLineEdit()
        self.search.setPlaceholderText("Введите часть названия или текста...")
        self.search.textChanged.connect(self._refresh)
        layout.addWidget(self.search)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(lambda _: self._accept_selected())
        layout.addWidget(self.list_widget, stretch=1)

        actions = QHBoxLayout()
        actions.addStretch(1)
        open_btn = QPushButton("Открыть")
        cancel_btn = QPushButton("Отмена")
        open_btn.clicked.connect(self._accept_selected)
        cancel_btn.clicked.connect(self.reject)
        actions.addWidget(open_btn)
        actions.addWidget(cancel_btn)
        layout.addLayout(actions)

        self._refresh()
        self.search.setFocus()

    def _refresh(self) -> None:
        query = self.search.text()
        items = self.tabs_store.search_closed(query)
        self.list_widget.clear()
        for tab in items:
            self._add_item(tab)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _add_item(self, tab: TabDraft) -> None:
        preview = (tab.text or "").replace("\n", " ").strip()
        if len(preview) > 90:
            preview = preview[:90] + "..."
        label = tab.title if not preview else f"{tab.title} - {preview}"
        item = QListWidgetItem(label)
        item.setData(Qt.ItemDataRole.UserRole, tab.tab_id)
        self.list_widget.addItem(item)

    def _accept_selected(self) -> None:
        item = self.list_widget.currentItem()
        if item is None:
            return
        self.selected_tab_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not self.selected_tab_id:
            return
        self.accept()
