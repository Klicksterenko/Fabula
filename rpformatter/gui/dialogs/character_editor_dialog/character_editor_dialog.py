from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QMessageBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QDateEdit,
)

from rpformatter.core.models.characters_store import CharactersStore
from rpformatter.core.world_time import compose_character_name, parse_birthday
from rpformatter.gui.theme import CHARACTER_EDITOR_DIALOG_QSS

from .item_editor_dialog import ItemEditorDialog
from .components.wardrobe_panel import WardrobePanel
from .components.presets_panel import PresetsPanel
from .components.outfit_panel import OutfitPanel


class CharacterEditorDialog(QDialog):
    """Полноценный редактор персонажа."""

    def __init__(
        self,
        store: CharactersStore,
        prompt_key: str,
        character_name: str,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._store = store
        self._prompt_key = prompt_key
        self._original_name = character_name
        self._current_name = character_name

        self.setWindowTitle(f"Редактирование — {character_name}")
        self.resize(1500, 900)
        self.setMinimumSize(1200, 820)

        self.setStyleSheet(CHARACTER_EDITOR_DIALOG_QSS)
        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(16)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        main_layout.addWidget(self.tabs)

        # TAB 1: Основная информация
        self._setup_info_tab()

        # TAB 2: Одежда и пресеты
        self._setup_clothing_tab()

        # Кнопки Save / Cancel
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self._save_and_close)
        self.buttons.rejected.connect(self.reject)
        save_button = self.buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_button = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if save_button:
            save_button.setText("Сохранить")
            save_button.setObjectName("PrimaryButton")
            save_button.setToolTip("Сохранить все изменения персонажа")
        if cancel_button:
            cancel_button.setText("Отмена")
            cancel_button.setObjectName("SecondaryButton")
        main_layout.addWidget(self.buttons)

    def _setup_info_tab(self):
        info_tab = QWidget()
        info_tab.setStyleSheet(CHARACTER_EDITOR_DIALOG_QSS)
        root_layout = QVBoxLayout(info_tab)
        root_layout.setContentsMargins(28, 24, 28, 24)
        root_layout.setSpacing(14)

        section_title = QLabel("Основные сведения")
        section_title.setObjectName("SectionTitle")
        root_layout.addWidget(section_title)

        info_layout = QFormLayout()
        info_layout.setSpacing(18)
        info_layout.setHorizontalSpacing(24)
        info_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        # Имя персонажа полностью удалено (теперь только отдельные поля)
        self.first_name_edit = QLineEdit()
        info_layout.addRow("Имя:", self.first_name_edit)

        self.last_name_edit = QLineEdit()
        info_layout.addRow("Фамилия:", self.last_name_edit)

        self.birth_date_edit = QDateEdit()
        self.birth_date_edit.setObjectName("birth_date_edit")
        self.birth_date_edit.setCalendarPopup(True)
        self.birth_date_edit.setDisplayFormat("yyyy-MM-dd")
        info_layout.addRow("Дата рождения:", self.birth_date_edit)

        self.gender_combo = QLineEdit()
        self.gender_combo.setPlaceholderText("Мужской / Женский / указать другой")
        info_layout.addRow("Пол:", self.gender_combo)

        root_layout.addLayout(info_layout)
        root_layout.addStretch(1)
        self.tabs.addTab(info_tab, "Основная информация")

    def _setup_clothing_tab(self):
        clothing_tab = QWidget()
        clothing_tab.setStyleSheet(CHARACTER_EDITOR_DIALOG_QSS)
        clothing_layout = QVBoxLayout(clothing_tab)
        clothing_layout.setContentsMargins(18, 18, 18, 18)
        clothing_layout.setSpacing(16)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        # Панели
        self.wardrobe_panel = WardrobePanel()
        self.presets_panel = PresetsPanel()
        self.outfit_panel = OutfitPanel()
        self.wardrobe_panel.setMinimumWidth(360)
        self.presets_panel.setMinimumWidth(360)
        self.outfit_panel.setMinimumWidth(360)

        splitter.addWidget(self.wardrobe_panel)
        splitter.addWidget(self.presets_panel)
        splitter.addWidget(self.outfit_panel)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 2)
        splitter.setStretchFactor(2, 2)
        splitter.setSizes([430, 430, 430])

        clothing_layout.addWidget(splitter)

        self.tabs.addTab(clothing_tab, "Одежда и пресеты")

        # Подключаем сигналы
        self._connect_signals()

    def _connect_signals(self):
        # Wardrobe
        self.wardrobe_panel.connect_add(self._add_clothing_item)
        self.wardrobe_panel.connect_edit(self._edit_clothing_item)
        self.wardrobe_panel.connect_delete(self._delete_clothing_item)

        # Presets
        self.presets_panel.connect_signals(
            self._add_preset,
            self._delete_preset,
            self._apply_preset_to_outfit,
            self._add_selected_from_wardrobe_to_preset,
            self._remove_from_preset,
        )
        self.presets_panel.presets_list.currentItemChanged.connect(self._on_preset_changed)

        # Outfit
        self.outfit_panel.connect_signals(
            self._add_selected_from_wardrobe_to_outfit,
            self._remove_from_outfit,
            self._clear_outfit,
        )

    def _load_data(self):
        details = self._store.get_character_details(self._prompt_key, self._original_name)

        self._current_details = details.copy()
        self._current_details.setdefault("clothing_items", [])
        self._current_details.setdefault("clothing_presets", {})
        self._current_details.setdefault("current_outfit", [])

        self.wardrobe_panel.set_items(self._current_details["clothing_items"])
        self.presets_panel.set_presets(self._current_details["clothing_presets"])
        self.outfit_panel.set_outfit(self._current_details["current_outfit"])

        # Заполняем поля редактора
        self.first_name_edit.setText(details.get("first_name", ""))
        self.last_name_edit.setText(details.get("last_name", ""))
        self.birth_date_edit.setDate(parse_birthday(details.get("birth_date", "")) or self.birth_date_edit.date())
        self.gender_combo.setText(CharactersStore.gender_label(details))

    def _add_clothing_item(self):
        dlg = ItemEditorDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new_item = dlg.get_item()
            if not new_item["name"]:
                return
            if any(it.get("name") == new_item["name"] for it in self._current_details["clothing_items"]):
                QMessageBox.warning(self, "Ошибка", "Предмет с таким названием уже есть в гардеробе.")
                return

            self._current_details["clothing_items"].append(new_item)
            self.wardrobe_panel.set_items(self._current_details["clothing_items"])

    def _edit_clothing_item(self):
        row = self.wardrobe_panel.current_row()
        if row < 0:
            return

        old_item = self._current_details["clothing_items"][row]
        old_name = old_item.get("name", "")

        dlg = ItemEditorDialog(old_item, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new_item = dlg.get_item()
        if not new_item["name"]:
            return

        if new_item["name"] != old_name and any(
            it.get("name") == new_item["name"]
            for it in self._current_details["clothing_items"]
            if it is not old_item
        ):
            QMessageBox.warning(self, "Ошибка", "Предмет с таким названием уже существует.")
            return

        # Обновляем в гардеробе
        self._current_details["clothing_items"][row] = new_item

        # Каскадное обновление
        for preset_items in self._current_details["clothing_presets"].values():
            for it in preset_items:
                if it.get("name") == old_name:
                    it.update(new_item)

        for it in self._current_details.get("current_outfit", []):
            if it.get("name") == old_name:
                it.update(new_item)

        self.wardrobe_panel.set_items(self._current_details["clothing_items"])
        self.outfit_panel.set_outfit(self._current_details["current_outfit"])

        # Обновляем предпросмотр
        self._on_preset_changed(self.presets_panel.presets_list.currentItem(), None)

    def _delete_clothing_item(self):
        row = self.wardrobe_panel.current_row()
        if row < 0:
            return

        item_name = self._current_details["clothing_items"][row].get("name", "")

        if QMessageBox.question(
            self, "Удалить предмет",
            f"Удалить «{item_name}» из гардероба?\n\n"
            "Он также будет удалён из всех пресетов и текущего наряда.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return

        # Удаляем из гардероба
        del self._current_details["clothing_items"][row]

        # Каскадное удаление
        for preset_items in self._current_details["clothing_presets"].values():
            preset_items[:] = [it for it in preset_items if it.get("name") != item_name]

        self._current_details["current_outfit"][:] = [
            it for it in self._current_details.get("current_outfit", []) if it.get("name") != item_name
        ]

        self.wardrobe_panel.set_items(self._current_details["clothing_items"])
        self.outfit_panel.set_outfit(self._current_details["current_outfit"])
        self._on_preset_changed(self.presets_panel.presets_list.currentItem(), None)

    def _add_preset(self):
        name, ok = QInputDialog.getText(self, "Новый пресет", "Название пресета:")
        if not ok or not (name := name.strip()):
            return
        if name in self._current_details["clothing_presets"]:
            QMessageBox.warning(self, "Ошибка", "Пресет уже существует.")
            return

        self._current_details["clothing_presets"][name] = []
        self.presets_panel.set_presets(self._current_details["clothing_presets"])
        self.presets_panel.presets_list.setCurrentRow(self.presets_panel.presets_list.count() - 1)

    def _delete_preset(self):
        name = self.presets_panel.current_preset_name()
        if not name:
            return
        if QMessageBox.question(self, "Удалить", f"Удалить пресет «{name}»?") == QMessageBox.StandardButton.Yes:
            self._current_details["clothing_presets"].pop(name, None)
            self.presets_panel.set_presets(self._current_details["clothing_presets"])
            self.presets_panel.preset_preview.clear()

    def _on_preset_changed(self, current: QListWidgetItem | None, previous):
        if not current:
            self.presets_panel.preset_preview.clear()
            return
        preset_name = current.text()
        items = self._current_details["clothing_presets"].get(preset_name, [])
        self.presets_panel.show_preset_preview(items)

    def _add_selected_from_wardrobe_to_preset(self):
        preset_name = self.presets_panel.current_preset_name()
        if not preset_name:
            QMessageBox.information(self, "Внимание", "Сначала выберите пресет.")
            return

        row = self.wardrobe_panel.current_row()
        if row < 0:
            QMessageBox.information(self, "Внимание", "Выберите предмет в гардеробе.")
            return

        item_copy = dict(self._current_details["clothing_items"][row])
        self._current_details["clothing_presets"][preset_name].append(item_copy)
        self._on_preset_changed(self.presets_panel.presets_list.currentItem(), None)

    def _remove_from_preset(self):
        preset_name = self.presets_panel.current_preset_name()
        if not preset_name:
            return

        row = self.presets_panel.current_preview_row()
        if row < 0:
            QMessageBox.information(self, "Внимание", "Выберите предмет в списке пресета.")
            return

        if QMessageBox.question(self, "Удалить", "Удалить выбранный предмет из пресета?") == QMessageBox.StandardButton.Yes:
            del self._current_details["clothing_presets"][preset_name][row]
            self._on_preset_changed(self.presets_panel.presets_list.currentItem(), None)

    def _apply_preset_to_outfit(self):
        preset_name = self.presets_panel.current_preset_name()
        if not preset_name:
            QMessageBox.information(self, "Внимание", "Выберите пресет.")
            return

        self._current_details["current_outfit"] = [
            dict(x) for x in self._current_details["clothing_presets"].get(preset_name, [])
        ]
        self.outfit_panel.set_outfit(self._current_details["current_outfit"])

    def _add_selected_from_wardrobe_to_outfit(self):
        row = self.wardrobe_panel.current_row()
        if row < 0:
            QMessageBox.information(self, "Внимание", "Выберите предмет в гардеробе.")
            return

        item_copy = dict(self._current_details["clothing_items"][row])
        self._current_details.setdefault("current_outfit", []).append(item_copy)
        self.outfit_panel.set_outfit(self._current_details["current_outfit"])

    def _remove_from_outfit(self):
        row = self.outfit_panel.current_row()
        if row < 0:
            return
        if QMessageBox.question(self, "Удалить", "Удалить предмет из текущего наряда?") == QMessageBox.StandardButton.Yes:
            del self._current_details["current_outfit"][row]
            self.outfit_panel.set_outfit(self._current_details["current_outfit"])

    def _clear_outfit(self):
        if QMessageBox.question(self, "Очистить", "Очистить весь текущий наряд?") == QMessageBox.StandardButton.Yes:
            self._current_details["current_outfit"] = []
            self.outfit_panel.set_outfit(self._current_details["current_outfit"])

    def _save_and_close(self):
        new_name = compose_character_name(
            self.first_name_edit.text().strip(),
            self.last_name_edit.text().strip(),
        )
        if not new_name:
            QMessageBox.warning(self, "Ошибка", "Имя персонажа не может быть пустым.")
            return

        if new_name != self._original_name:
            snapshot = self._store.get_snapshot(self._prompt_key)
            if new_name in snapshot.characters:
                QMessageBox.warning(self, "Ошибка", "Персонаж с таким именем уже существует.")
                return
            self._store.rename_character(self._prompt_key, self._original_name, new_name)
            self._current_name = new_name

        details = {
            "first_name": self.first_name_edit.text().strip(),
            "last_name": self.last_name_edit.text().strip(),
            "birth_date": self.birth_date_edit.date().toString("yyyy-MM-dd"),
            "gender": "",
            "gender_custom": "",
            "clothing_items": self._current_details["clothing_items"],
            "clothing_presets": self._current_details["clothing_presets"],
            "current_outfit": self._current_details.get("current_outfit", []),
        }

        gender_text = self.gender_combo.text().strip()
        if gender_text.lower() in ("мужской", "мужчина"):
            details["gender"] = "male"
        elif gender_text.lower() in ("женский", "женщина"):
            details["gender"] = "female"
        elif gender_text.lower() in ("указать другой", "другой", "другое"):
            details["gender"] = "other"
            details["gender_custom"] = gender_text
        else:
            details["gender"] = ""

        self._store.update_character_details(self._prompt_key, self._current_name, details)
        self.accept()