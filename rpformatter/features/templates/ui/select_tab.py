from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.templates_store import TemplatesStore
from rpformatter.features.editor.ui.actions import insert_text
from rpformatter.features.templates.domain.placeholders import (
    extract_character_placeholders,
    render_template,
)


class SelectTemplateTab(QWidget):
    """Вкладка выбора шаблона: поиск, список, предпросмотр, параметры."""

    def __init__(
            self,
            characters_store: CharactersStore,
            templates_store: TemplatesStore,
            parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._characters_store = characters_store
        self._templates_store = templates_store
        self._prompt_key = ""
        self._editor = None
        self._current_template: Optional[dict] = None
        self._character_combos: dict[str, QComboBox] = {}

        self._build_ui()

    # ---------------------------------------------------------- публичное

    def set_editor(self, editor) -> None:
        self._editor = editor

    def set_prompt_key(self, prompt_key: str) -> None:
        self._prompt_key = prompt_key
        self._refresh_character_combos()
        self._update_preview()

    def refresh_list(self) -> None:
        self._populate(self.search_edit.text())

    # ---------------------------------------------------------- UI

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск шаблонов...")
        self.search_edit.textChanged.connect(self._populate)
        layout.addWidget(self.search_edit)

        self._list = QListWidget()
        self._list.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self._list)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)

        content_layout.addWidget(QLabel("Предпросмотр:"))
        self._preview = QTextEdit()
        self._preview.setReadOnly(True)
        content_layout.addWidget(self._preview)

        content_layout.addWidget(QLabel("Параметры:"))
        self._combos_container = QWidget()
        self._combos_layout = QVBoxLayout(self._combos_container)
        self._combos_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self._combos_container)

        scroll.setWidget(content)
        layout.addWidget(scroll)

        insert_btn = QPushButton("Вставить в текст")
        insert_btn.clicked.connect(self._insert_current)
        layout.addWidget(insert_btn)

        self._combos_container.setVisible(False)

    # ---------------------------------------------------------- список

    def _populate(self, filter_text: str = "") -> None:
        self._list.clear()
        needle = (filter_text or "").lower()
        for tmpl in self._templates_store.get_all():
            if needle and needle not in tmpl["name"].lower() and needle not in tmpl["text"].lower():
                continue
            item = QListWidgetItem(tmpl["name"])
            item.setData(Qt.ItemDataRole.UserRole, tmpl)
            self._list.addItem(item)

    def _on_selection_changed(self) -> None:
        current = self._list.currentItem()
        if current is None:
            self._current_template = None
            self._preview.clear()
            self._clear_combos()
            return
        self._current_template = current.data(Qt.ItemDataRole.UserRole)
        self._refresh_character_combos()
        self._update_preview()

    # ---------------------------------------------------------- комбобоксы

    def _refresh_character_combos(self) -> None:
        self._clear_combos()
        if self._current_template is None:
            return

        placeholders = extract_character_placeholders(self._current_template["text"])
        if not placeholders:
            return

        characters = self._available_characters()

        for placeholder in placeholders:
            label = QLabel(f"{placeholder}:")
            combo = QComboBox()
            combo.setEditable(True)
            combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            combo.addItems(characters)
            combo.currentTextChanged.connect(self._update_preview)
            self._combos_layout.addWidget(label)
            self._combos_layout.addWidget(combo)
            self._character_combos[placeholder] = combo

        self._combos_layout.addStretch()
        self._combos_container.setVisible(True)

    def _clear_combos(self) -> None:
        while self._combos_layout.count():
            child = self._combos_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.deleteLater()
        self._character_combos.clear()
        self._combos_container.setVisible(False)

    def _available_characters(self) -> list[str]:
        if not (self._characters_store and self._prompt_key):
            return []
        return list(self._characters_store.get_snapshot(self._prompt_key).characters)

    # ---------------------------------------------------------- предпросмотр

    def _current_character_values(self) -> dict[str, str]:
        """Системные плейсхолдеры, разрешаемые автоматически."""
        if not (self._characters_store and self._prompt_key):
            return {"CurrentCharacter": "", "CurrentCharacterS": ""}
        current = self._characters_store.get_snapshot(self._prompt_key).current_character or ""
        first_name = current.split(" ", 1)[0] if current else ""
        return {"CurrentCharacter": current, "CurrentCharacterS": first_name}

    def _collect_values(self) -> dict[str, str]:
        values = self._current_character_values()
        for placeholder, combo in self._character_combos.items():
            values[placeholder] = combo.currentText()
        return values

    def _update_preview(self) -> None:
        if self._current_template is None:
            self._preview.clear()
            return
        rendered = render_template(self._current_template["text"], self._collect_values())
        self._preview.setPlainText(rendered)

    # ---------------------------------------------------------- вставка

    def _insert_current(self) -> None:
        if self._current_template is None:
            return
        if self._editor is None:
            QMessageBox.warning(self, "Ошибка", "Нет активного редактора для вставки.")
            return
        text = self._preview.toPlainText()
        if text:
            insert_text(self._editor, text)
