from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class WardrobePanel(QWidget):
    """Панель гардероба (все предметы одежды)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: list[dict] = []
        self._visible_rows: list[int] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        title = QLabel("Гардероб")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.meta_label = QLabel("0 предметов")
        self.meta_label.setObjectName("SectionHint")
        layout.addWidget(self.meta_label)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Фильтр по категории, названию или описанию")
        self.filter_edit.textChanged.connect(self._fill_list)
        layout.addWidget(self.filter_edit)

        self.items_list = QListWidget()
        layout.addWidget(self.items_list, stretch=1)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        self.btn_add = QPushButton("Создать")
        self.btn_edit = QPushButton("Редактировать")
        self.btn_delete = QPushButton("Удалить")

        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.btn_edit)
        btn_layout.addWidget(self.btn_delete)
        layout.addLayout(btn_layout)

    def set_items(self, items: list[dict]) -> None:
        self._items = items
        self._fill_list()

    def get_items(self) -> list[dict]:
        return self._items

    def _fill_list(self) -> None:
        self.items_list.clear()
        self._visible_rows.clear()
        query = self.filter_edit.text().strip().lower()

        for row, item in enumerate(self._items):
            cat = item.get("category", "Другое")
            name = item.get("name", "—")
            desc = item.get("description", "")

            haystack = f"{cat} {name} {desc}".lower()
            if query and query not in haystack:
                continue

            self.items_list.addItem(f"[{cat}] {name}")
            self._visible_rows.append(row)

        self.meta_label.setText(f"Показано: {len(self._visible_rows)} из {len(self._items)}")

    # Методы для внешнего подключения сигналов
    def connect_add(self, slot):
        self.btn_add.clicked.connect(slot)

    def connect_edit(self, slot):
        self.btn_edit.clicked.connect(slot)

    def connect_delete(self, slot):
        self.btn_delete.clicked.connect(slot)

    def current_row(self) -> int:
        visible_row = self.items_list.currentRow()
        if visible_row < 0 or visible_row >= len(self._visible_rows):
            return -1
        return self._visible_rows[visible_row]

    def current_item_data(self) -> dict | None:
        row = self.current_row()
        if row >= 0 and row < len(self._items):
            return self._items[row]
        return None