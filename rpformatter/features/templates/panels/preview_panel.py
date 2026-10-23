"""Правая панель в режиме выбора: предпросмотр, параметры, вставка."""

from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.features.editor.ui.actions import insert_text
from rpformatter.features.templates.domain.placeholders import (
    associated_character_placeholder,
    extract_character_placeholders,
    extract_gender_var_placeholders,
    render_template,
)


class TemplatePreviewPanel(QWidget):
    """Предпросмотр шаблона с параметрами и кнопкой вставки."""

    def __init__(self, characters_store: CharactersStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PreviewPanel")
        self._characters_store = characters_store
        self._prompt_key = ""
        self._editor = None
        self._current_template: Optional[dict] = None
        self._character_combos: dict[str, QComboBox] = {}
        self._gender_labels: dict[str, QLabel] = {}
        self._build_ui()

    # ---------------------------------------------------------- публичное

    def set_editor(self, editor) -> None:
        self._editor = editor

    def set_prompt_key(self, prompt_key: str) -> None:
        """Переключает сеттинг, сохраняя состояние комбобоксов.

        Гендерные варианты уже сохранены в шаблоне — их не пересоздаём.
        Обновляются только списки персонажей; информационные метки
        пересчитываются в :meth:`_update_preview`.
        """
        self._prompt_key = prompt_key
        self._refresh_character_lists()
        self._update_preview()

    def set_template(self, template: dict | None) -> None:
        """Переключает шаблон, сохраняя состояние при «том же» шаблоне."""
        if template is None:
            self._current_template = None
            self._preview.clear()
            self._clear_params()
            return
        if (self._current_template
                and self._current_template.get("name") == template.get("name")
                and self._current_template.get("text") == template.get("text")
                and self._current_template.get("gender_vars") == template.get("gender_vars")):
            return
        self._current_template = template
        self._refresh_params()
        self._update_preview()

    # ---------------------------------------------------------- UI

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(4, 4, 4, 4)
        content_layout.setSpacing(8)

        title = QLabel("Предпросмотр:")
        title.setObjectName("SectionTitle")
        content_layout.addWidget(title)
        self._preview = QTextEdit()
        self._preview.setReadOnly(True)
        content_layout.addWidget(self._preview)

        params_label = QLabel("Параметры:")
        params_label.setObjectName("SectionTitle")
        content_layout.addWidget(params_label)
        self._params_container = QWidget()
        self._params_layout = QVBoxLayout(self._params_container)
        self._params_layout.setContentsMargins(0, 0, 0, 0)
        self._params_layout.setSpacing(8)
        content_layout.addWidget(self._params_container)
        content_layout.addStretch(1)

        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        insert_btn = QPushButton("Вставить в текст")
        insert_btn.setObjectName("PrimaryButton")
        insert_btn.clicked.connect(self._insert_current)
        layout.addWidget(insert_btn)

        self._params_container.setVisible(False)

    # ---------------------------------------------------------- параметры

    def _refresh_params(self) -> None:
        """Создаёт комбобоксы для ``{CharacterN}`` и метки для ``{GenderVarN}``."""
        self._clear_params()
        if self._current_template is None:
            return

        text = self._current_template["text"]
        char_placeholders = extract_character_placeholders(text)
        gender_placeholders = extract_gender_var_placeholders(text)
        if not char_placeholders and not gender_placeholders:
            return

        characters = self._available_characters()

        for placeholder in char_placeholders:
            label = QLabel(f"{{{placeholder}}}:")
            combo = QComboBox()
            combo.setEditable(True)
            combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            combo.addItems(characters)
            combo.currentTextChanged.connect(self._update_preview)
            self._params_layout.addWidget(label)
            self._params_layout.addWidget(combo)
            self._character_combos[placeholder] = combo

        # Для {GenderVarN} — только информационная метка. Варианты М/Ж
        # заданы автором шаблона и подставляются автоматически по полу
        # выбранного персонажа.
        for placeholder in gender_placeholders:
            label = QLabel()
            label.setObjectName("GenderVarInfo")
            self._params_layout.addWidget(label)
            self._gender_labels[placeholder] = label

        self._params_layout.addStretch()
        self._params_container.setVisible(True)

    def _refresh_character_lists(self) -> None:
        """Обновляет списки персонажей в существующих комбобоксах."""
        characters = self._available_characters()
        for combo in self._character_combos.values():
            current = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(characters)
            combo.setCurrentText(current)
            combo.blockSignals(False)

    def _clear_params(self) -> None:
        while self._params_layout.count():
            child = self._params_layout.takeAt(0)
            w = child.widget()
            if w is not None:
                w.deleteLater()
        self._character_combos.clear()
        self._gender_labels.clear()
        self._params_container.setVisible(False)

    def _available_characters(self) -> list[str]:
        if not (self._characters_store and self._prompt_key):
            return []
        return list(self._characters_store.get_snapshot(self._prompt_key).characters)

    # ---------------------------------------------------------- резолвинг

    def _get_gender(self, character_name: str) -> str | None:
        if not (self._characters_store and self._prompt_key and character_name):
            return None
        try:
            return self._characters_store.get_gender(self._prompt_key, character_name)
        except AttributeError:
            return None

    def _resolve_character_for_gender(self, gender_var_name: str) -> str:
        """Чей гендер использовать для ``{GenderVarN}``.

        1. Персонаж из связанного ``{CharacterN}`` (если он в шаблоне).
        2. Иначе — текущий персонаж сеттинга.
        """
        assoc = associated_character_placeholder(gender_var_name)
        combo = self._character_combos.get(assoc)
        if combo is None and assoc == "Character1":
            combo = self._character_combos.get("Character")
        if combo is not None:
            return combo.currentText()
        return self._current_character_values()["CurrentCharacter"]

    # ---------------------------------------------------------- предпросмотр

    def _current_character_values(self) -> dict[str, str]:
        if not (self._characters_store and self._prompt_key):
            return {"CurrentCharacter": "", "CurrentCharacterS": ""}
        current = self._characters_store.get_snapshot(self._prompt_key).current_character or ""
        first_name = current.split(" ", 1)[0] if current else ""
        return {"CurrentCharacter": current, "CurrentCharacterS": first_name}

    def _collect_values(self) -> dict[str, str]:
        values = self._current_character_values()

        for placeholder, combo in self._character_combos.items():
            values[placeholder] = combo.currentText()

        stored = (self._current_template or {}).get("gender_vars", {})
        for name in self._gender_labels.keys():
            variants = stored.get(name, {})
            character = self._resolve_character_for_gender(name)
            gender = self._get_gender(character) or "male"
            variant = variants.get(gender, "") or ""
            if variant:
                values[name] = variant
            # Если вариант пуст — не добавляем в values, плейсхолдер
            # останется в предпросмотре, автор увидит, что забыл заполнить.

        return values

    def _update_preview(self, *_args) -> None:
        self._sync_gender_labels()
        if self._current_template is None:
            self._preview.clear()
            return
        rendered = render_template(self._current_template["text"], self._collect_values())
        self._preview.setPlainText(rendered)

    def _sync_gender_labels(self) -> None:
        stored = (self._current_template or {}).get("gender_vars", {})
        for name, label in self._gender_labels.items():
            character = self._resolve_character_for_gender(name)
            gender = self._get_gender(character)
            variants = stored.get(name, {})
            variant = variants.get(gender or "male", "")

            if not character:
                label.setText(f"{{{name}}} — персонаж не определён")
            elif not variant:
                label.setText(f"{{{name}}} — варианты не заданы в шаблоне")
            elif gender == "female":
                label.setText(f"{{{name}}} → для {character} (жен.)")
            elif gender == "male":
                label.setText(f"{{{name}}} → для {character} (муж.)")
            else:
                label.setText(f"{{{name}}} → для {character} (пол не указан, муж. вариант)")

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
