from __future__ import annotations

import re
import easyaccess as ea
from typing import Dict, List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QLineEdit, QListWidget, QListWidgetItem, QTextEdit,
    QComboBox, QPushButton, QMessageBox, QLabel, QScrollArea
)

from rpformatter.core.models.characters_store import CharactersStore
from rpformatter.gui.theme import TEMPLATES_POPUP_QSS
from rpformatter.gui.widgets.output_editor.actions import insert_text
from rpformatter.core.models.templates_store import TemplatesStore
from .edit_dialog import TemplateEditDialog


class TemplatesPopup(QDialog):
    """Попап для выбора и управления шаблонами."""

    def __init__(self, characters_store: CharactersStore, templates_store: TemplatesStore,
                 parent=None):
        super().__init__(parent)
        self.characters_store = characters_store
        self.templates_store = templates_store
        self._current_editor = None
        self._prompt_key = ""

        self.setWindowTitle("Шаблоны текста")
        self.setMinimumSize(650, 600)
        self.setWindowFlags(Qt.Tool)
        self.setModal(False)
        self.setStyleSheet(TEMPLATES_POPUP_QSS)

        layout = QVBoxLayout(self)

        self.tab_widget = QTabWidget()
        layout.addWidget(self.tab_widget)

        # Вкладка выбора
        self.select_tab = QWidget()
        self._setup_select_tab()
        self.tab_widget.addTab(self.select_tab, "Выбор шаблона")

        # Вкладка управления
        self.manage_tab = QWidget()
        self._setup_manage_tab()
        self.tab_widget.addTab(self.manage_tab, "Управление")

        close_btn = QPushButton("Закрыть")
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self._refresh_select_list()
        self._refresh_manage_list()

    def set_editor(self, editor):
        """Устанавливает текущий редактор для вставки."""
        self._current_editor = editor

    def set_prompt_key(self, prompt_key: str):
        """Устанавливает ключ текущего промпта (для получения списка персонажей)."""
        self._prompt_key = prompt_key
        self._refresh_character_combos()

    # ---------- Вкладка "Выбор шаблона" ----------
    def _setup_select_tab(self):
        main_layout = QVBoxLayout(self.select_tab)

        # Поиск
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск шаблонов...")
        self.search_edit.textChanged.connect(self._filter_select_list)
        main_layout.addWidget(self.search_edit)

        # Список шаблонов
        self.select_list = QListWidget()
        self.select_list.itemSelectionChanged.connect(self._on_select_item_changed)
        main_layout.addWidget(self.select_list)

        # Скролл-область для предпросмотра и комбобоксов
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)

        # Предпросмотр
        scroll_layout.addWidget(QLabel("Предпросмотр:"))
        self.preview_edit = QTextEdit()
        self.preview_edit.setReadOnly(True)
        scroll_layout.addWidget(self.preview_edit)

        # Контейнер для динамических комбобоксов
        scroll_layout.addWidget(QLabel("Параметры:"))
        self.combos_container = QWidget()
        self.combos_layout = QVBoxLayout(self.combos_container)
        self.combos_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.addWidget(self.combos_container)

        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll)

        # Кнопка вставки
        insert_btn = QPushButton("Вставить в текст")
        insert_btn.clicked.connect(self._insert_current_template)
        main_layout.addWidget(insert_btn)

        self._current_template_data = None
        self._character_combos: Dict[str, QComboBox] = {}

    def _refresh_select_list(self, filter_text=""):
        self.select_list.clear()
        for tmpl in self.templates_store.get_all():
            name = tmpl["name"]
            text = tmpl["text"]
            if filter_text and filter_text.lower() not in name.lower() and filter_text.lower() not in text.lower():
                continue
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, tmpl)
            self.select_list.addItem(item)

    def _filter_select_list(self):
        self._refresh_select_list(self.search_edit.text())

    def _on_select_item_changed(self):
        current = self.select_list.currentItem()
        if not current:
            self._current_template_data = None
            self.preview_edit.clear()
            self._clear_character_combos()
            return
        self._current_template_data = current.data(Qt.UserRole)
        self._refresh_character_combos()
        self._update_preview()

    def _extract_character_placeholders(self, text: str) -> List[str]:
        """Извлекает все плейсхолдеры вида {Character}, {Character2}, {CharacterX}."""
        pattern = r"\{Character(\d*)\}"
        matches = re.findall(pattern, text, re.IGNORECASE)
        result = []
        for num in matches:
            if num == "":
                name = "Character"
            else:
                name = f"Character{num}"
            if name not in result:
                result.append(name)
        return result

    def _refresh_character_combos(self):
        """Создаёт комбобоксы для каждого уникального character-плейсхолдера."""
        self._clear_character_combos()
        if not self._current_template_data:
            return

        text = self._current_template_data["text"]
        placeholders = self._extract_character_placeholders(text)

        if not placeholders:
            return

        # Получаем список персонажей
        characters_list = []
        if self.characters_store and self._prompt_key:
            snapshot = self.characters_store.get_snapshot(self._prompt_key)
            characters_list = snapshot.characters

        for placeholder in placeholders:
            label = QLabel(placeholder + ":")
            combo = QComboBox()
            combo.setEditable(True)
            combo.setInsertPolicy(QComboBox.NoInsert)
            combo.addItems(characters_list)
            combo.currentTextChanged.connect(self._update_preview)

            self.combos_layout.addWidget(label)
            self.combos_layout.addWidget(combo)
            self._character_combos[placeholder] = combo

        self.combos_layout.addStretch()
        self.combos_container.setVisible(True)

    def _clear_character_combos(self):
        """Удаляет все динамические комбобоксы."""
        # Удаляем все виджеты из комбос-лейаута
        while self.combos_layout.count():
            child = self.combos_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        self._character_combos.clear()
        self.combos_container.setVisible(False)

    def _update_preview(self):
        if not self._current_template_data:
            self.preview_edit.clear()
            return

        text = self._current_template_data["text"]

        # Замена {CurrentCharacter}
        if self.characters_store and self._prompt_key:
            snapshot = self.characters_store.get_snapshot(self._prompt_key)
            current_char = snapshot.current_character or ""
        else:
            current_char = ""

        text = text.replace("{CurrentCharacter}", current_char)
        text = text.replace("{CurrentCharacterS}", ea.s().split(" ").index(0).from_(current_char))

        # Замена всех {CharacterX} из данных комбобоксов
        for placeholder, combo in self._character_combos.items():
            # placeholder может быть "Character" или "Character2"
            value = combo.currentText() if combo else ""
            # Подставляем в шаблон как {Character} или {Character2}
            if placeholder == "Character":
                text = text.replace("{Character}", value)
            else:
                text = text.replace("{" + placeholder + "}", value)

        self.preview_edit.setPlainText(text)

    def _insert_current_template(self):
        if not self._current_template_data:
            return
        if self._current_editor is None:
            QMessageBox.warning(self, "Ошибка", "Нет активного редактора для вставки.")
            return
        final_text = self.preview_edit.toPlainText()
        if final_text:
            insert_text(self._current_editor, final_text)

    # ---------- Вкладка "Управление" ----------
    def _setup_manage_tab(self):
        layout = QVBoxLayout(self.manage_tab)

        self.manage_list = QListWidget()
        self.manage_list.setDragEnabled(True)
        self.manage_list.setAcceptDrops(True)
        self.manage_list.setDropIndicatorShown(True)
        self.manage_list.setDragDropMode(QListWidget.InternalMove)
        self.manage_list.model().rowsMoved.connect(self._on_manage_rows_moved)
        layout.addWidget(self.manage_list)

        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("Добавить")
        self.add_btn.clicked.connect(self._add_template)
        self.edit_btn = QPushButton("Редактировать")
        self.edit_btn.clicked.connect(self._edit_selected_template)
        self.delete_btn = QPushButton("Удалить")
        self.delete_btn.clicked.connect(self._delete_selected_template)
        self.up_btn = QPushButton("Вверх")
        self.up_btn.clicked.connect(self._move_up_selected)
        self.down_btn = QPushButton("Вниз")
        self.down_btn.clicked.connect(self._move_down_selected)

        for btn in (self.add_btn, self.edit_btn, self.delete_btn, self.up_btn, self.down_btn):
            btn_layout.addWidget(btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def _refresh_manage_list(self):
        self.manage_list.clear()
        for tmpl in self.templates_store.get_all():
            item = QListWidgetItem(tmpl["name"])
            item.setData(Qt.UserRole, tmpl)
            self.manage_list.addItem(item)

    def _get_selected_manage_item(self):
        current = self.manage_list.currentItem()
        if not current:
            return None, None
        return self.manage_list.row(current), current.data(Qt.UserRole)

    def _add_template(self):
        dialog = TemplateEditDialog(parent=self)
        if dialog.exec():
            name, text = dialog.get_data()
            if not name:
                QMessageBox.warning(self, "Ошибка", "Название не может быть пустым.")
                return
            if self.templates_store.add(name, text):
                self._refresh_manage_list()
                self._refresh_select_list(self.search_edit.text())
            else:
                QMessageBox.warning(self, "Ошибка", f"Шаблон с именем '{name}' уже существует.")

    def _edit_selected_template(self):
        _, tmpl = self._get_selected_manage_item()
        if not tmpl:
            QMessageBox.information(self, "Редактирование", "Выберите шаблон.")
            return
        old_name = tmpl["name"]
        old_text = tmpl["text"]
        dialog = TemplateEditDialog(old_name, old_text, parent=self)
        if dialog.exec():
            new_name, new_text = dialog.get_data()
            if not new_name:
                QMessageBox.warning(self, "Ошибка", "Название не может быть пустым.")
                return
            if self.templates_store.update(old_name, new_name, new_text):
                self._refresh_manage_list()
                self._refresh_select_list(self.search_edit.text())
                if self._current_template_data and self._current_template_data["name"] == old_name:
                    self._current_template_data = self.templates_store.get(new_name)
                    self._refresh_character_combos()
                    self._update_preview()
            else:
                QMessageBox.warning(self, "Ошибка", f"Не удалось обновить шаблон. Возможно, имя '{new_name}' уже занято.")

    def _delete_selected_template(self):
        _, tmpl = self._get_selected_manage_item()
        if not tmpl:
            QMessageBox.information(self, "Удаление", "Выберите шаблон.")
            return
        reply = QMessageBox.question(self, "Удалить шаблон",
                                     f"Удалить шаблон '{tmpl['name']}'?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.templates_store.delete(tmpl["name"])
            self._refresh_manage_list()
            self._refresh_select_list(self.search_edit.text())
            if self._current_template_data and self._current_template_data["name"] == tmpl["name"]:
                self._current_template_data = None
                self.preview_edit.clear()
                self._clear_character_combos()

    def _move_up_selected(self):
        idx, tmpl = self._get_selected_manage_item()
        if idx is not None and idx > 0:
            self.templates_store.move_up(tmpl["name"])
            self._refresh_manage_list()
            self.manage_list.setCurrentRow(idx-1)
            self._refresh_select_list(self.search_edit.text())

    def _move_down_selected(self):
        idx, tmpl = self._get_selected_manage_item()
        if idx is not None and idx < self.manage_list.count()-1:
            self.templates_store.move_down(tmpl["name"])
            self._refresh_manage_list()
            self.manage_list.setCurrentRow(idx+1)
            self._refresh_select_list(self.search_edit.text())

    def _on_manage_rows_moved(self):
        new_order = []
        for i in range(self.manage_list.count()):
            item = self.manage_list.item(i)
            tmpl = item.data(Qt.UserRole)
            new_order.append(tmpl["name"])
        self.templates_store.set_order(new_order)
        self._refresh_select_list(self.search_edit.text())