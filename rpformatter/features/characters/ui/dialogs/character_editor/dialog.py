"""Диалог редактора персонажа.

:class:`CharacterEditorDialog` — слой представления поверх
:class:`~rpformatter.features.characters.ui.dialogs.character_editor.model.CharacterEditorModel`.
Диалог создаёт три панели, связывает их сигналы с моделью и
обрабатывает пользовательский ввод — подтверждения удаления,
ввод имени пресета, открытие дочернего диалога предмета.

Вся логика изменения данных — в модели. Здесь только «показать
вопрос», «получить ответ», «дёрнуть метод модели».
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QInputDialog,
    QListWidgetItem,
    QMessageBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme import CHARACTER_EDITOR_DIALOG_QSS
from rpformatter.core.stores.characters_store import CharactersStore
from .item_editor_dialog import ItemEditorDialog
from .model import CharacterEditorModel
from .panels.outfit_panel import OutfitPanel
from .panels.presets_panel import PresetsPanel
from .panels.wardrobe_panel import WardrobePanel


class CharacterEditorDialog(QDialog):
    """Полноценный редактор персонажа: гардероб, пресеты, наряд.

    Три колонки в одной вкладке:

    - :class:`~rpformatter.features.characters.ui.dialogs.character_editor.panels.wardrobe_panel.WardrobePanel`
      — все предметы персонажа.
    - :class:`~rpformatter.features.characters.ui.dialogs.character_editor.panels.presets_panel.PresetsPanel`
      — именованные наборы предметов.
    - :class:`~rpformatter.features.characters.ui.dialogs.character_editor.panels.outfit_panel.OutfitPanel`
      — что персонаж носит прямо сейчас.

    Данные для редактирования берутся из
    :class:`~rpformatter.core.stores.characters_store.CharactersStore`
    один раз — в конструкторе :class:`CharacterEditorModel`. Изменения
    пишутся в стор только при нажатии «Сохранить»; закрытие через
    «Отмена» отбрасывает правки.
    """

    def __init__(
            self,
            store: CharactersStore,
            prompt_key: str,
            character_name: str,
            parent: QWidget | None = None,
    ):
        """Открывает редактор для указанного персонажа.

        Args:
            store: Стор персонажей. Используется для загрузки и
                сохранения обвеса.
            prompt_key: Название сеттинга.
            character_name: Полное имя персонажа.
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self._model = CharacterEditorModel(store, prompt_key, character_name, parent=self)

        self.setWindowTitle(f"Редактирование — {character_name}")
        self.resize(1500, 900)
        self.setMinimumSize(1200, 820)
        self.setStyleSheet(CHARACTER_EDITOR_DIALOG_QSS)

        self._setup_ui()
        self._connect_signals()
        self._refresh_all()

    # ============================================================
    # UI
    # ============================================================

    def _setup_ui(self) -> None:
        """Собирает структуру диалога: вкладки сверху, кнопки снизу."""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(16)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        main_layout.addWidget(self.tabs)

        self._setup_clothing_tab()
        self._setup_buttons(main_layout)

    def _setup_buttons(self, main_layout: QVBoxLayout) -> None:
        """Создаёт нижнюю панель с кнопками «Сохранить» и «Отмена».

        Кнопка «Сохранить» получает objectName ``PrimaryButton`` и
        связывается с :meth:`_on_save`. «Отмена» получает
        ``SecondaryButton`` и вызывает ``reject``.

        Args:
            main_layout: Layout, в который добавится панель кнопок.
        """
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self._on_save)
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

    def _setup_clothing_tab(self) -> None:
        """Создаёт вкладку «Одежда и пресеты» с тремя колонками.

        Колонки расположены в :class:`~PySide6.QtWidgets.QSplitter`,
        чтобы пользователь мог менять пропорции. Минимальная ширина
        каждой — 360 px, начальное распределение — поровну.
        """
        clothing_tab = QWidget()
        clothing_tab.setStyleSheet(CHARACTER_EDITOR_DIALOG_QSS)
        clothing_layout = QVBoxLayout(clothing_tab)
        clothing_layout.setContentsMargins(18, 18, 18, 18)
        clothing_layout.setSpacing(16)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.wardrobe_panel = WardrobePanel()
        self.presets_panel = PresetsPanel()
        self.outfit_panel = OutfitPanel()
        for panel in (self.wardrobe_panel, self.presets_panel, self.outfit_panel):
            panel.setMinimumWidth(360)

        splitter.addWidget(self.wardrobe_panel)
        splitter.addWidget(self.presets_panel)
        splitter.addWidget(self.outfit_panel)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 2)
        splitter.setStretchFactor(2, 2)
        splitter.setSizes([430, 430, 430])

        clothing_layout.addWidget(splitter)
        self.tabs.addTab(clothing_tab, "Одежда и пресеты")

    # ============================================================
    # Сигналы
    # ============================================================

    def _connect_signals(self) -> None:
        """Связывает кнопки панелей с обработчиками и модель с refresh-ами.

        Два направления:

        - **UI → обработчики:** кнопки панелей вызывают методы диалога,
          которые шлют вопросы пользователю и дёргают модель.
        - **Модель → UI:** три сигнала модели подписаны на методы
          перерисовки панелей. Диалог не обновляет панели вручную —
          только через подписку на модель.
        """
        # UI -> обработчики
        self.wardrobe_panel.connect_add(self._on_add_item)
        self.wardrobe_panel.connect_edit(self._on_edit_item)
        self.wardrobe_panel.connect_delete(self._on_delete_item)

        self.presets_panel.connect_signals(
            self._on_add_preset,
            self._on_delete_preset,
            self._on_apply_preset,
            self._on_add_to_preset,
            self._on_remove_from_preset,
        )
        self.presets_panel.presets_list.currentItemChanged.connect(
            self._on_preset_selection_changed
        )

        self.outfit_panel.connect_signals(
            self._on_add_to_outfit,
            self._on_remove_from_outfit,
            self._on_clear_outfit,
        )

        # Модель -> представление
        self._model.wardrobe_changed.connect(self._refresh_wardrobe)
        self._model.presets_changed.connect(self._refresh_presets)
        self._model.outfit_changed.connect(self._refresh_outfit)

    # ============================================================
    # Первичное наполнение / refresh
    # ============================================================

    def _refresh_all(self) -> None:
        """Перерисовывает все три панели. Вызывается один раз при старте."""
        self._refresh_wardrobe()
        self._refresh_presets()
        self._refresh_outfit()

    def _refresh_wardrobe(self) -> None:
        """Обновляет список гардероба из модели."""
        self.wardrobe_panel.set_items(self._model.clothing_items)

    def _refresh_presets(self) -> None:
        """Обновляет список пресетов и превью выбранного."""
        self.presets_panel.set_presets(self._model.presets)
        self._refresh_preset_preview()

    def _refresh_outfit(self) -> None:
        """Обновляет список текущего наряда."""
        self.outfit_panel.set_outfit(self._model.outfit)

    def _refresh_preset_preview(self) -> None:
        """Обновляет состав выбранного пресета в нижнем списке.

        Если ничего не выбрано, показывает пустой список.
        """
        name = self.presets_panel.current_preset_name()
        items = self._model.preset_items(name) if name else []
        self.presets_panel.show_preset_preview(items)

    # ============================================================
    # Гардероб
    # ============================================================

    def _on_add_item(self) -> None:
        """Создаёт новый предмет через диалог и добавляет в гардероб.

        Если имя пустое или занято — показывает предупреждение. Логика
        валидации — в
        :meth:`~rpformatter.features.characters.ui.dialogs.character_editor.model.CharacterEditorModel.add_clothing_item`.
        """
        dlg = ItemEditorDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        if not self._model.add_clothing_item(dlg.get_item()):
            QMessageBox.warning(
                self, "Ошибка",
                "Предмет с таким названием уже есть в гардеробе.",
            )

    def _on_edit_item(self) -> None:
        """Редактирует выделенный предмет через диалог.

        Каскадные обновления (пресеты и наряд) выполняет модель. Если
        имя конфликтует с другим предметом — предупреждение.
        """
        row = self.wardrobe_panel.current_row()
        if row < 0:
            return
        item = self._model.item_at(row)
        if item is None:
            return

        dlg = ItemEditorDialog(item, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        if not self._model.update_clothing_item(row, dlg.get_item()):
            QMessageBox.warning(
                self, "Ошибка",
                "Предмет с таким названием уже существует.",
            )

    def _on_delete_item(self) -> None:
        """Удаляет выделенный предмет из гардероба с подтверждением.

        Предупреждение явно упоминает, что предмет пропадёт и из
        пресетов, и из наряда — пользователь должен понимать область
        действия.
        """
        row = self.wardrobe_panel.current_row()
        if row < 0:
            return
        item = self._model.item_at(row)
        if item is None:
            return

        if QMessageBox.question(
                self,
                "Удалить предмет",
                f"Удалить «{item.get('name', '')}» из гардероба?\n\n"
                "Он также будет удалён из всех пресетов и текущего наряда.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return

        self._model.delete_clothing_item(row)

    # ============================================================
    # Пресеты
    # ============================================================

    def _on_add_preset(self) -> None:
        """Создаёт новый пресет через :class:`~PySide6.QtWidgets.QInputDialog`.

        После создания выделяет пресет в списке — с учётом активного
        фильтра, поэтому поиск идёт через ``findItems``, а не по
        индексу последнего элемента.
        """
        name, ok = QInputDialog.getText(self, "Новый пресет", "Название пресета:")
        if not ok:
            return
        if not self._model.add_preset(name):
            QMessageBox.warning(
                self, "Ошибка",
                "Пресет уже существует или имя пустое.",
            )
            return

        # Выделяем только что созданный пресет (учитывая активный фильтр)
        matches = self.presets_panel.presets_list.findItems(
            name.strip(), Qt.MatchFlag.MatchExactly
        )
        if matches:
            self.presets_panel.presets_list.setCurrentItem(matches[0])

    def _on_delete_preset(self) -> None:
        """Удаляет выделенный пресет с подтверждением.

        Предметы пресета не трогаются — они остаются в гардеробе.
        """
        name = self.presets_panel.current_preset_name()
        if not name:
            return
        if QMessageBox.question(
                self, "Удалить", f"Удалить пресет «{name}»?"
        ) != QMessageBox.StandardButton.Yes:
            return
        self._model.delete_preset(name)

    def _on_preset_selection_changed(
            self, _current: QListWidgetItem | None, _previous
    ) -> None:
        """Обновляет превью при смене выделенного пресета.

        Вызывается автоматически при изменении выделения в списке
        пресетов.
        """
        self._refresh_preset_preview()

    def _on_add_to_preset(self) -> None:
        """Копирует выделенный предмет гардероба в выбранный пресет.

        Требует одновременно выделенного пресета и выделенного предмета
        гардероба. Если чего-то не хватает — показывает подсказку.
        """
        preset_name = self.presets_panel.current_preset_name()
        if not preset_name:
            QMessageBox.information(self, "Внимание", "Сначала выберите пресет.")
            return

        row = self.wardrobe_panel.current_row()
        if row < 0:
            QMessageBox.information(self, "Внимание", "Выберите предмет в гардеробе.")
            return

        self._model.add_item_to_preset(preset_name, row)

    def _on_remove_from_preset(self) -> None:
        """Удаляет выделенный предмет из выбранного пресета.

        Индекс берётся через :meth:`PresetsPanel.current_preview_row` —
        это исходный индекс, а не визуальная строка после сортировки.
        """
        preset_name = self.presets_panel.current_preset_name()
        if not preset_name:
            return

        row = self.presets_panel.current_preview_row()
        if row < 0:
            QMessageBox.information(
                self, "Внимание", "Выберите предмет в списке пресета."
            )
            return

        if QMessageBox.question(
                self, "Удалить", "Удалить выбранный предмет из пресета?"
        ) != QMessageBox.StandardButton.Yes:
            return

        self._model.remove_item_from_preset(preset_name, row)

    def _on_apply_preset(self) -> None:
        """Заменяет текущий наряд содержимым выбранного пресета.

        Прежний наряд отбрасывается без подтверждения — это
        неразрушающая операция, наряд не хранится как отдельная
        сущность, всегда можно набрать заново.
        """
        preset_name = self.presets_panel.current_preset_name()
        if not preset_name:
            QMessageBox.information(self, "Внимание", "Выберите пресет.")
            return
        self._model.apply_preset_to_outfit(preset_name)

    # ============================================================
    # Текущий наряд
    # ============================================================

    def _on_add_to_outfit(self) -> None:
        """Копирует выделенный предмет гардероба в текущий наряд."""
        row = self.wardrobe_panel.current_row()
        if row < 0:
            QMessageBox.information(self, "Внимание", "Выберите предмет в гардеробе.")
            return
        self._model.add_item_to_outfit(row)

    def _on_remove_from_outfit(self) -> None:
        """Удаляет выделенный предмет из наряда с подтверждением.

        Индекс — исходный, не визуальный: панель наряда хранит мапинг
        и возвращает корректный индекс через :meth:`OutfitPanel.current_row`.
        """
        row = self.outfit_panel.current_row()
        if row < 0:
            return
        if QMessageBox.question(
                self, "Удалить", "Удалить предмет из текущего наряда?"
        ) != QMessageBox.StandardButton.Yes:
            return
        self._model.remove_item_from_outfit(row)

    def _on_clear_outfit(self) -> None:
        """Удаляет все предметы из наряда с подтверждением."""
        if QMessageBox.question(
                self, "Очистить", "Очистить весь текущий наряд?"
        ) != QMessageBox.StandardButton.Yes:
            return
        self._model.clear_outfit()

    # ============================================================
    # Сохранение
    # ============================================================

    def _on_save(self) -> None:
        """Пишет изменения в стор и закрывает диалог.

        Единственное место, где данные покидают модель и попадают в
        постоянное хранилище. До этого момента все правки живут в
        копии модели и будут отброшены при закрытии через «Отмена».
        """
        self._model.save()
        self.accept()
