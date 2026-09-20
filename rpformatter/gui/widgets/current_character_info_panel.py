from __future__ import annotations

import qtawesome as qta

from PySide6.QtCore import Signal, QSize
from PySide6.QtWidgets import (
    QApplication,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.models.characters_store import CharactersStore
from rpformatter.gui.theme import CURRENT_CHARACTER_INFO_QSS, apply_panel_ui_fonts, ui_font, FONT_PT_BODY


class CurrentCharacterInfoPanel(QWidget):
    """Верхняя панель с информацией о текущем выбранном персонаже."""

    details_updated = Signal()

    # Порядок категорий для сортировки
    CATEGORY_ORDER = {
        "Головной убор": 0,
        "Верх": 1,
        "Низ": 2,
        "Обувь": 3,
        "Аксессуары": 4,
        "Другое": 5,
    }

    def __init__(self, characters_store: CharactersStore, parent: QWidget | None = None):
        super().__init__(parent)
        self._store = characters_store
        self._current_prompt_key = ""
        self._current_character = ""

        self.setObjectName("rp_current_character_info")

        self.setStyleSheet(CURRENT_CHARACTER_INFO_QSS)
        self._setup_ui()

        # Подключаемся к сигналу хранилища
        self._store.character_details_updated.connect(self._on_character_details_updated)
        self._store.world_state_updated.connect(self._on_world_state_updated)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)

        # Имя персонажа + возраст в скобках
        self.name_label = QLabel("Персонаж не выбран")
        self.name_label.setObjectName("character_name")
        layout.addWidget(self.name_label)

        # Одежда — текущий наряд
        clothing_group = QGroupBox("Текущий наряд")
        clothing_group.setObjectName("current_outfit_group")
        clothing_layout = QVBoxLayout(clothing_group)
        clothing_layout.setContentsMargins(12, 8, 12, 12)
        clothing_layout.setSpacing(10)

        self.clothing_list = QListWidget()
        self.clothing_list.setStyleSheet(CURRENT_CHARACTER_INFO_QSS)
        clothing_layout.addWidget(self.clothing_list, stretch=1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch(1)

        self.btn_edit = QPushButton("Редактировать персонажа")
        self.btn_edit.setIcon(qta.icon("fa5s.edit", color="#ffffff"))
        self.btn_edit.setIconSize(QSize(16, 16))
        self.btn_edit.clicked.connect(self._open_editor_dialog)

        self.btn_describe = QPushButton("Описать одежду")
        self.btn_describe.setIcon(qta.icon("fa5s.list-ul", color="#ffffff"))
        self.btn_describe.setIconSize(QSize(16, 16))
        self.btn_describe.clicked.connect(self._describe_outfit)

        btn_layout.addWidget(self.btn_edit)
        btn_layout.addWidget(self.btn_describe)
        clothing_layout.addLayout(btn_layout)

        layout.addWidget(clothing_group, stretch=1)
        layout.addStretch(0)

        apply_panel_ui_fonts(self)
        self.clothing_list.setFont(ui_font(FONT_PT_BODY))

    def set_character(self, prompt_key: str, character_name: str) -> None:
        self._current_prompt_key = prompt_key
        self._current_character = character_name
        self._refresh()

    def _on_character_details_updated(self, prompt_key: str, character_name: str):
        if (prompt_key == self._current_prompt_key and
                character_name == self._current_character):
            self._refresh()
            self.details_updated.emit()

    def _on_world_state_updated(self):
        if self._current_character:
            self._refresh()
            self.details_updated.emit()

    def _refresh(self) -> None:
        if not self._current_character:
            self.name_label.setText("Персонаж не выбран")
            self.clothing_list.clear()
            return

        details = self._store.get_character_details(self._current_prompt_key, self._current_character)

        age = self._store.display_age(self._current_prompt_key, self._current_character)
        age_text = f" ({age})" if age is not None else ""

        self.name_label.setText(f"👤 {self._current_character}{age_text}")

        parts = [f"👤 {self._current_character}"]
        if age is not None:
            parts.append(f"({age})")
        header = " ".join(parts)
        self.name_label.setText(header)

        # Обновляем список одежды с сортировкой по категориям
        self._fill_sorted_clothing_list(details.get("current_outfit", []))

    def _fill_sorted_clothing_list(self, outfit: list[dict]) -> None:
        """Заполняет список одежды с сортировкой по категориям."""
        self.clothing_list.clear()

        if not outfit:
            self.clothing_list.addItem("Одежда не выбрана")
            return

        # Сортируем элементы по порядку категорий
        sorted_outfit = sorted(
            outfit,
            key=lambda item: (
                self.CATEGORY_ORDER.get(item.get("category", "Другое"), 999),  # неизвестные категории в конец
                item.get("name", "").lower()  # внутри категории — по алфавиту (опционально)
            )
        )

        for item in sorted_outfit:
            cat = item.get("category", "Другое")
            name = item.get("name", "—")
            self.clothing_list.addItem(f"[{cat}] {name}")

    def _open_editor_dialog(self) -> None:
        if not self._current_character:
            return

        from rpformatter.gui.dialogs.character_editor_dialog import CharacterEditorDialog

        dialog = CharacterEditorDialog(
            store=self._store,
            prompt_key=self._current_prompt_key,
            character_name=self._current_character,
            parent=self
        )
        if dialog.exec() == dialog.DialogCode.Accepted:
            self._refresh()
            self.details_updated.emit()

    def _describe_outfit(self) -> None:
        if not self._current_character:
            return

        details = self._store.get_character_details(self._current_prompt_key, self._current_character)
        outfit = details.get("current_outfit", [])

        if not outfit:
            QMessageBox.information(self, "Одежда", "Текущий наряд пуст.")
            return

        text = self._generate_outfit_description(outfit)

        QApplication.clipboard().setText(text)
        QMessageBox.information(
            self,
            "Описание готово",
            "Пошаговое описание внешнего вида скопировано в буфер обмена.\n\nМожно вставить в редактор."
        )

    def _generate_outfit_description(self, outfit: list[dict]) -> str:
        """Пошаговое описание с сохранением порядка категорий."""
        category_order = ["Головной убор", "Верх", "Низ", "Обувь", "Аксессуары", "Другое"]

        grouped = {}
        for item in outfit:
            cat = item.get("category", "Другое")
            grouped.setdefault(cat, []).append(item)

        lines = [f"**Внешний вид {self._current_character}**", ""]

        for cat in category_order:
            if cat in grouped:
                for item in grouped[cat]:
                    name = item.get("name", "—")
                    desc = item.get("description", "").strip()
                    line = f"• **{cat}**: {name}"
                    if desc:
                        line += f" — {desc}"
                    lines.append(line)

        # Остальные категории (если есть)
        for cat in grouped:
            if cat not in category_order:
                for item in grouped[cat]:
                    name = item.get("name", "—")
                    desc = item.get("description", "").strip()
                    line = f"• **{cat}**: {name}"
                    if desc:
                        line += f" — {desc}"
                    lines.append(line)

        return "\n".join(lines)