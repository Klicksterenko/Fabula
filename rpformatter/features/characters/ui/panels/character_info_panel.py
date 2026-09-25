from __future__ import annotations

import qtawesome as qta

from PySide6.QtCore import QSize, Signal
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

from rpformatter.app.theme import (
    CURRENT_CHARACTER_INFO_QSS,
    FONT_PT_BODY,
    apply_panel_ui_fonts,
    ui_font,
)
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.features.characters.domain.outfit import (
    format_outfit_summary,
    sort_outfit_by_category,
)


class CurrentCharacterInfoPanel(QWidget):
    """Верхняя панель с информацией о текущем выбранном персонаже."""

    details_updated = Signal()

    def __init__(self, characters_store: CharactersStore, parent: QWidget | None = None):
        super().__init__(parent)
        self._store = characters_store
        self._current_prompt_key = ""
        self._current_character = ""

        self.setObjectName("rp_current_character_info")
        self.setStyleSheet(CURRENT_CHARACTER_INFO_QSS)
        self._setup_ui()

        self._store.character_details_updated.connect(self._on_character_details_updated)
        self._store.world_state_updated.connect(self._on_world_state_updated)

    # ========================================================
    # UI
    # ========================================================

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)

        self.name_label = QLabel("Персонаж не выбран")
        self.name_label.setObjectName("character_name")
        layout.addWidget(self.name_label)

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

    # ========================================================
    # Публичное API / реакции на стор
    # ========================================================

    def set_character(self, prompt_key: str, character_name: str) -> None:
        self._current_prompt_key = prompt_key
        self._current_character = character_name
        self._refresh()

    def _on_character_details_updated(self, prompt_key: str, character_name: str) -> None:
        if (
            prompt_key == self._current_prompt_key
            and character_name == self._current_character
        ):
            self._refresh()
            self.details_updated.emit()

    def _on_world_state_updated(self) -> None:
        if self._current_character:
            self._refresh()
            self.details_updated.emit()

    # ========================================================
    # Refresh
    # ========================================================

    def _refresh(self) -> None:
        if not self._current_character:
            self.name_label.setText("Персонаж не выбран")
            self.clothing_list.clear()
            return

        details = self._store.get_character_details(
            self._current_prompt_key, self._current_character
        )
        age = self._store.display_age(self._current_prompt_key, self._current_character)
        age_text = f" ({age})" if age is not None else ""
        self.name_label.setText(f"👤 {self._current_character}{age_text}")

        self._fill_sorted_clothing_list(details.get("current_outfit", []))

    def _fill_sorted_clothing_list(self, outfit: list[dict]) -> None:
        self.clothing_list.clear()
        if not outfit:
            self.clothing_list.addItem("Одежда не выбрана")
            return

        for item in sort_outfit_by_category(outfit):
            cat = item.get("category", "Другое")
            name = item.get("name", "—")
            self.clothing_list.addItem(f"[{cat}] {name}")

    # ========================================================
    # Действия
    # ========================================================

    def _open_editor_dialog(self) -> None:
        if not self._current_character:
            return

        from rpformatter.features.characters.ui.dialogs.character_editor import (
            CharacterEditorDialog,
        )

        dialog = CharacterEditorDialog(
            store=self._store,
            prompt_key=self._current_prompt_key,
            character_name=self._current_character,
            parent=self,
        )
        if dialog.exec() == dialog.DialogCode.Accepted:
            self._refresh()
            self.details_updated.emit()

    def _describe_outfit(self) -> None:
        if not self._current_character:
            return

        details = self._store.get_character_details(
            self._current_prompt_key, self._current_character
        )
        outfit = details.get("current_outfit", [])
        if not outfit:
            QMessageBox.information(self, "Одежда", "Текущий наряд пуст.")
            return

        text = format_outfit_summary(outfit, self._current_character)
        QApplication.clipboard().setText(text)
        QMessageBox.information(
            self,
            "Описание готово",
            "Пошаговое описание внешнего вида скопировано в буфер обмена.\n\n"
            "Можно вставить в редактор.",
        )