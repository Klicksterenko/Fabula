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

from rpformatter.features.characters.domain.outfit import sort_outfit_by_category


class PresetsPanel(QWidget):
    """Панель работы с пресетами одежды."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._presets: dict[str, list[dict]] = {}
        self._preview_rows: list[int] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        title = QLabel("Пресеты одежды")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.meta_label = QLabel("0 пресетов")
        self.meta_label.setObjectName("SectionHint")
        layout.addWidget(self.meta_label)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Фильтр пресетов по названию")
        self.filter_edit.textChanged.connect(self._apply_presets_filter)
        layout.addWidget(self.filter_edit)

        self.presets_list = QListWidget()
        layout.addWidget(self.presets_list)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        self.btn_add = QPushButton("Создать")
        self.btn_delete = QPushButton("Удалить")
        self.btn_apply = QPushButton("Применить как текущий наряд")
        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.btn_delete)
        btn_layout.addWidget(self.btn_apply)
        layout.addLayout(btn_layout)

        self.preview_title = QLabel("Состав пресета")
        self.preview_title.setObjectName("SectionTitle")
        layout.addWidget(self.preview_title)

        self.preview_meta_label = QLabel("0 предметов")
        self.preview_meta_label.setObjectName("SectionHint")
        layout.addWidget(self.preview_meta_label)

        self.preset_preview = QListWidget()
        self.preset_preview.setMinimumHeight(160)
        layout.addWidget(self.preset_preview)

        preview_btn_layout = QHBoxLayout()
        preview_btn_layout.setSpacing(8)
        self.btn_add_to_preset = QPushButton("Добавить из гардероба")
        self.btn_remove_from_preset = QPushButton("Удалить из пресета")
        preview_btn_layout.addWidget(self.btn_add_to_preset)
        preview_btn_layout.addWidget(self.btn_remove_from_preset)
        layout.addLayout(preview_btn_layout)

    def set_presets(self, presets: dict[str, list[dict]]) -> None:
        self._presets = presets
        selected = self.current_preset_name()
        self.presets_list.clear()
        query = self.filter_edit.text().strip().lower()
        shown = 0

        for name in self._presets:
            if query and query not in name.lower():
                continue
            self.presets_list.addItem(name)
            shown += 1

        self.meta_label.setText(f"Показано: {shown} из {len(self._presets)}")

        if selected:
            matches = self.presets_list.findItems(selected, 0)
            if matches:
                self.presets_list.setCurrentItem(matches[0])

    def _apply_presets_filter(self):
        self.set_presets(self._presets)

    def current_preset_name(self) -> str | None:
        item = self.presets_list.currentItem()
        return item.text() if item else None

    def connect_signals(self, add_slot, delete_slot, apply_slot,
                        add_to_preset_slot, remove_from_preset_slot):
        self.btn_add.clicked.connect(add_slot)
        self.btn_delete.clicked.connect(delete_slot)
        self.btn_apply.clicked.connect(apply_slot)
        self.btn_add_to_preset.clicked.connect(add_to_preset_slot)
        self.btn_remove_from_preset.clicked.connect(remove_from_preset_slot)

    def show_preset_preview(self, items: list[dict]) -> None:
        self.preset_preview.clear()
        self._preview_rows.clear()

        order = {id(it): i for i, it in enumerate(items)}
        sorted_items = sort_outfit_by_category(items)

        for item in sorted_items:
            cat = item.get("category", "Другое")
            name = item.get("name", "—")
            self.preset_preview.addItem(f"[{cat}] {name}")
            self._preview_rows.append(order[id(item)])

        self.preview_meta_label.setText(f"{len(items)} предметов")

    def current_preview_row(self) -> int:
        visual_row = self.preset_preview.currentRow()
        if visual_row < 0 or visual_row >= len(self._preview_rows):
            return -1
        return self._preview_rows[visual_row]
