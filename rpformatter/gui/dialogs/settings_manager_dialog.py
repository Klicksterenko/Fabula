from __future__ import annotations

from copy import deepcopy

import qtawesome as qta
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.models.settings_prompts_store import (
    SettingEntry,
    SettingsPromptsStore,
)
from rpformatter.gui.dialogs.lore_character_dialog import LoreCharacterDialog
from rpformatter.gui.dialogs.story_note_dialog import StoryNoteDialog
from rpformatter.gui.theme import SETTINGS_DIALOG_QSS, apply_panel_ui_fonts


def _gender_label(gender: str) -> str:
    return {
        "male": "Мужской",
        "female": "Женский",
        "other": "Другой",
        "": "—",
    }.get(gender or "", gender or "—")


def _shorten(text: str, limit: int = 40) -> str:
    one_line = " ".join((text or "").split())
    if len(one_line) <= limit:
        return one_line
    return one_line[: limit - 1].rstrip() + "…"


class SettingsManagerWidget(QWidget):
    """Редактор сеттингов: список слева, табы справа."""

    saved = Signal()
    current_setting_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None, *, embedded: bool = False, initial_prompt_key: str | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SettingsManagerWidget")
        self._embedded = embedded
        if embedded:
            self.setStyleSheet(SETTINGS_DIALOG_QSS)

        self._initial_prompt_key = initial_prompt_key

        self._store = SettingsPromptsStore()
        self._baseline = self._store.snapshot_entries()
        self._entries: list[SettingEntry] = deepcopy(self._baseline)
        self._default_chat_url = self._store.default_chat_url
        self._current_id: str | None = None
        self._dirty = False
        self._loading_form = False
        self._rebuilding_list = False
        self._form_snapshots: dict[str, SettingEntry] = {}

        self._build_ui()
        apply_panel_ui_fonts(self)
        self._rebuild_list(select_first=True)

        initial_id: str | None = None
        if initial_prompt_key:
            for e in self._entries:
                if e.title == initial_prompt_key:
                    initial_id = e.entry_id
                    break
        self._rebuild_list(select_first=(initial_id is None), select_id=initial_id)

    # ========================================================
    # ПУБЛИЧНОЕ
    # ========================================================

    def is_dirty(self) -> bool:
        return self._dirty

    def try_save(self) -> bool:
        self._flush_form_to_entry()
        default_url = self.default_url_edit.text().strip()
        try:
            renames = self._store.detect_renames(self._baseline, self._entries)
            self._store.save(self._entries, default_url, renames=renames)
        except ValueError as exc:
            QMessageBox.warning(self, "Проверка", str(exc))
            return False
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{exc}")
            return False

        self._baseline = self._store.snapshot_entries()
        self._entries = deepcopy(self._baseline)
        self._default_chat_url = self._store.default_chat_url
        self.default_url_edit.setText(self._default_chat_url)
        self._dirty = False
        self._rebuild_list(select_id=self._current_id)
        self._update_dirty_badge()
        self.saved.emit()

        current = self._entry_by_id(self._current_id) if self._current_id else None
        if current is not None and current.title:
            self.current_setting_changed.emit(current.title)

        if not self._embedded:
            QMessageBox.information(self, "Сохранено", "Сеттинги обновлены.")
        return True

    def confirm_discard_if_dirty(self) -> bool:
        return self._confirm_discard_if_dirty()

    # ========================================================
    # UI
    # ========================================================

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        margins = (8, 4, 8, 4) if self._embedded else (20, 18, 20, 16)
        root.setContentsMargins(*margins)
        root.setSpacing(14 if not self._embedded else 8)

        header = QHBoxLayout()
        if not self._embedded:
            title_col = QVBoxLayout()
            title_col.setSpacing(2)
            title = QLabel("Сеттинги")
            title.setObjectName("DialogTitle")
            subtitle = QLabel("Промпты, чаты DeepSeek, лорбук и предупреждения")
            subtitle.setObjectName("DialogSubtitle")
            title_col.addWidget(title)
            title_col.addWidget(subtitle)
            header.addLayout(title_col, stretch=1)

        self.dirty_badge = QLabel("")
        self.dirty_badge.setObjectName("DialogSubtitle")
        self.dirty_badge.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(self.dirty_badge)
        root.addLayout(header)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        # ---------- Sidebar ----------
        sidebar = QWidget()
        sidebar.setObjectName("SettingsSidebar")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 12, 12, 12)
        sidebar_layout.setSpacing(10)

        sidebar_layout.addWidget(QLabel("Список сеттингов"))
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("SettingsList")
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        sidebar_layout.addWidget(self.list_widget, stretch=1)

        list_tools = QHBoxLayout()
        list_tools.setSpacing(6)
        self.add_btn = self._icon_btn("fa5s.plus", "Новый сеттинг", self._add_entry)
        self.dup_btn = self._icon_btn("fa5s.copy", "Дублировать", self._duplicate_entry)
        self.del_btn = self._icon_btn("fa5s.trash-alt", "Удалить", self._delete_entry, danger=True)
        list_tools.addWidget(self.add_btn)
        list_tools.addWidget(self.dup_btn)
        list_tools.addWidget(self.del_btn)
        list_tools.addStretch(1)
        sidebar_layout.addLayout(list_tools)

        default_label = QLabel("URL чата по умолчанию")
        default_label.setObjectName("SectionTitle")
        sidebar_layout.addWidget(default_label)
        self.default_url_edit = QLineEdit()
        self.default_url_edit.setPlaceholderText("https://chat.deepseek.com/")
        self.default_url_edit.setText(self._default_chat_url)
        self.default_url_edit.textChanged.connect(self._mark_dirty)
        sidebar_layout.addWidget(self.default_url_edit)

        path_hint = QLabel(f"Файл: {self._store.path}")
        path_hint.setObjectName("FieldHint")
        path_hint.setWordWrap(True)
        sidebar_layout.addWidget(path_hint)

        splitter.addWidget(sidebar)

        # ---------- Form (tabs) ----------
        form_pane = QWidget()
        form_pane.setObjectName("SettingsFormPane")
        form_outer = QVBoxLayout(form_pane)
        form_outer.setContentsMargins(12, 8, 8, 8)
        form_outer.setSpacing(8)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        form_outer.addWidget(self.tabs, stretch=1)

        self._build_tab_main()
        self._build_tab_characters()
        self._build_tab_story()
        self._build_tab_warning()
        self._build_tab_preview()

        self.empty_state = QLabel(
            "Выберите сеттинг слева или создайте новый кнопкой «+»"
        )
        self.empty_state.setObjectName("DialogSubtitle")
        self.empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form_outer.addWidget(self.empty_state)
        self.empty_state.hide()

        splitter.addWidget(form_pane)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([250, 750])
        root.addWidget(splitter, stretch=1)

        # ---------- Footer ----------
        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self._on_cancel)
        self.save_btn = QPushButton("Сохранить")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.clicked.connect(self._on_save)
        footer.addWidget(cancel_btn)
        footer.addWidget(self.save_btn)
        if not self._embedded:
            root.addLayout(footer)

        self._set_form_enabled(False)

    # ---------- Таб "Основное" ----------

    def _build_tab_main(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        layout.addWidget(self._section_title("Название сеттинга"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Например, «Острые Козырьки»")
        self.title_edit.textChanged.connect(self._on_form_edited)
        layout.addWidget(self.title_edit)
        layout.addWidget(self._field_hint("Отображается в выпадающем списке редактора"))

        layout.addSpacing(8)

        layout.addWidget(self._section_title("Чат DeepSeek"))
        self.chat_url_edit = QLineEdit()
        self.chat_url_edit.setPlaceholderText("Ссылка на чат DeepSeek для этого сеттинга")
        self.chat_url_edit.textChanged.connect(self._on_form_edited)
        layout.addWidget(self.chat_url_edit)
        layout.addWidget(
            self._field_hint("Пусто — используется URL по умолчанию из левой панели")
        )

        layout.addStretch(1)
        self.tabs.addTab(tab, "Основное")

    # ---------- Таб "Персонажи" ----------

    def _build_tab_characters(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        layout.addWidget(self._section_title("Персонажи лорбука"))
        layout.addWidget(self._field_hint(
            "Управляемые персонажи попадают в панель слева и имеют одежду. "
            "Остальные — просто записи в лорбуке."
        ))

        self.lore_table = QTableWidget(0, 6)
        self.lore_table.setHorizontalHeaderLabels(
            ["Имя", "Фамилия", "Дата рождения", "Пол", "Управляемый", "Заметки"]
        )
        self.lore_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lore_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lore_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.lore_table.setAlternatingRowColors(True)
        self.lore_table.verticalHeader().setVisible(False)
        self.lore_table.verticalHeader().setDefaultSectionSize(28)
        self.lore_table.doubleClicked.connect(self._on_edit_lore_character)

        header = self.lore_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.lore_table.setColumnWidth(0, 140)
        self.lore_table.setColumnWidth(1, 140)
        self.lore_table.setColumnWidth(2, 110)
        self.lore_table.setColumnWidth(3, 90)
        self.lore_table.setColumnWidth(4, 100)

        layout.addWidget(self.lore_table, stretch=1)

        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.lore_add_btn = self._icon_btn(
            "fa5s.user-plus", "Добавить персонажа", self._on_add_lore_character
        )
        self.lore_edit_btn = self._icon_btn(
            "fa5s.pen", "Редактировать", self._on_edit_lore_character
        )
        self.lore_del_btn = self._icon_btn(
            "fa5s.trash-alt", "Удалить", self._on_delete_lore_character, danger=True
        )
        tools.addWidget(self.lore_add_btn)
        tools.addWidget(self.lore_edit_btn)
        tools.addWidget(self.lore_del_btn)
        tools.addStretch(1)
        layout.addLayout(tools)

        self.tabs.addTab(tab, "Персонажи")

    # ---------- Таб "Сюжет" ----------

    def _build_tab_story(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        layout.addWidget(self._section_title("Сюжетные заметки"))
        layout.addWidget(self._field_hint(
            "Отдельные записи по лору и сюжету: заклинания, артефакты, места, фракции. "
            "Каждая заметка имеет название и многострочный текст."
        ))

        self.story_table = QTableWidget(0, 2)
        self.story_table.setHorizontalHeaderLabels(["Название", "Краткое описание"])
        self.story_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.story_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.story_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.story_table.setAlternatingRowColors(True)
        self.story_table.verticalHeader().setVisible(False)
        self.story_table.verticalHeader().setDefaultSectionSize(28)
        self.story_table.doubleClicked.connect(self._on_edit_story_note)

        header = self.story_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.story_table.setColumnWidth(0, 240)

        layout.addWidget(self.story_table, stretch=1)

        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.story_add_btn = self._icon_btn(
            "fa5s.plus", "Добавить заметку", self._on_add_story_note
        )
        self.story_edit_btn = self._icon_btn(
            "fa5s.pen", "Редактировать", self._on_edit_story_note
        )
        self.story_del_btn = self._icon_btn(
            "fa5s.trash-alt", "Удалить", self._on_delete_story_note, danger=True
        )
        tools.addWidget(self.story_add_btn)
        tools.addWidget(self.story_edit_btn)
        tools.addWidget(self.story_del_btn)
        tools.addStretch(1)
        layout.addLayout(tools)

        self.tabs.addTab(tab, "Сюжет")

    # ---------- Таб "Warning" ----------

    def _build_tab_warning(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(self._section_title("Предупреждение (warning)"))
        header.addStretch(1)
        self.warning_counter = QLabel("0 симв.")
        self.warning_counter.setObjectName("CharCounter")
        header.addWidget(self.warning_counter)
        layout.addLayout(header)

        layout.addWidget(self._field_hint(
            "Инструкции, о которых ИИ постоянно забывает в этой ролевой игре."
        ))

        self.warning_edit = QPlainTextEdit()
        self.warning_edit.setPlaceholderText(
            "Например: персонажи не существуют, чтобы игроку было комфортно."
        )
        self.warning_edit.textChanged.connect(self._on_form_edited)
        self.warning_edit.textChanged.connect(self._update_counters)
        layout.addWidget(self.warning_edit, stretch=1)

        self.tabs.addTab(tab, "Warning")

    # ---------- Таб "Превью" ----------

    def _build_tab_preview(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(self._section_title("Итоговый дамп"))
        header.addStretch(1)
        refresh_btn = QPushButton("Обновить")
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self._refresh_preview)
        copy_btn = QPushButton("Копировать")
        copy_btn.setObjectName("PrimaryButton")
        copy_btn.clicked.connect(self._copy_preview_to_clipboard)
        header.addWidget(refresh_btn)
        header.addWidget(copy_btn)
        layout.addLayout(header)

        layout.addWidget(self._field_hint(
            "Итоговый текст: этот блок пойдёт в промпт DeepSeek."
        ))

        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setPlaceholderText("Нажмите «Обновить», чтобы собрать дамп.")
        layout.addWidget(self.preview_edit, stretch=1)

        self.tabs.addTab(tab, "Превью")

    # ========================================================
    # ХЕЛПЕРЫ UI
    # ========================================================

    @staticmethod
    def _section_title(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("SectionTitle")
        return label

    @staticmethod
    def _field_hint(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("FieldHint")
        label.setWordWrap(True)
        return label

    @staticmethod
    def _divider() -> QFrame:
        line = QFrame()
        line.setObjectName("SectionDivider")
        line.setFrameShape(QFrame.Shape.HLine)
        return line

    def _icon_btn(
        self,
        icon_name: str,
        tooltip: str,
        handler,
        *,
        danger: bool = False,
    ) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("DangerButton" if danger else "IconToolButton")
        btn.setIcon(qta.icon(icon_name, color="#d4d4d4" if not danger else "#fca5a5"))
        btn.setIconSize(QSize(14, 14))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(handler)
        return btn

    # ========================================================
    # ДАННЫЕ
    # ========================================================

    def _entry_by_id(self, entry_id: str) -> SettingEntry | None:
        for entry in self._entries:
            if entry.entry_id == entry_id:
                return entry
        return None

    def _list_item_for_id(self, entry_id: str) -> QListWidgetItem | None:
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item and item.data(Qt.ItemDataRole.UserRole) == entry_id:
                return item
        return None

    def _rebuild_list(self, *, select_first: bool = False, select_id: str | None = None) -> None:
        self._rebuilding_list = True
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for entry in self._entries:
            item = QListWidgetItem(entry.title or "Без названия")
            item.setData(Qt.ItemDataRole.UserRole, entry.entry_id)
            item.setToolTip(
                f"{entry.title}\n"
                f"Чат: {entry.deepseek_chat_url or '(по умолчанию)'}"
            )
            self.list_widget.addItem(item)

        target_id = select_id or self._current_id
        row = 0
        if target_id:
            for i in range(self.list_widget.count()):
                if self.list_widget.item(i).data(Qt.ItemDataRole.UserRole) == target_id:
                    row = i
                    break
        elif select_first and self.list_widget.count():
            target_id = self.list_widget.item(0).data(Qt.ItemDataRole.UserRole)

        if self.list_widget.count():
            self.list_widget.setCurrentRow(row)
            self._current_id = self.list_widget.item(row).data(Qt.ItemDataRole.UserRole)
        else:
            self._current_id = None

        self._load_form_for_current()
        self.list_widget.blockSignals(False)
        self._rebuilding_list = False
        self._update_dirty_badge()

    def _set_form_enabled(self, enabled: bool) -> None:
        for widget in (
                self.title_edit,
                self.chat_url_edit,
                self.warning_edit,
                self.story_table,
                self.story_add_btn,
                self.story_edit_btn,
                self.story_del_btn,
                self.lore_table,
                self.lore_add_btn,
                self.lore_edit_btn,
                self.lore_del_btn,
                self.dup_btn,
                self.del_btn,
        ):
            widget.setEnabled(enabled)
        self.empty_state.setVisible(not enabled)

    def _load_form_for_current(self) -> None:
        self._loading_form = True
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            self.title_edit.clear()
            self.chat_url_edit.clear()
            self.warning_edit.clear()
            self.preview_edit.clear()
            self.lore_table.setRowCount(0)
            self._set_form_enabled(False)
            self._loading_form = False
            self._update_counters()
            return

        self._set_form_enabled(True)
        self._form_snapshots[entry.entry_id] = deepcopy(entry)
        self.title_edit.setText(entry.title)
        self.chat_url_edit.setText(entry.deepseek_chat_url)
        self.warning_edit.setPlainText(entry.warning_prompt)
        self.preview_edit.clear()
        self._refresh_lore_table()
        self._loading_form = False
        self._update_counters()
        self._refresh_story_table()

    def _flush_form_to_entry(self) -> None:
        if self._loading_form or not self._current_id:
            return
        entry = self._entry_by_id(self._current_id)
        if entry is None:
            return
        entry.title = self.title_edit.text().strip() or "Без названия"
        entry.deepseek_chat_url = self.chat_url_edit.text().strip()

        item = self._list_item_for_id(self._current_id)
        if item is not None:
            item.setText(entry.title)
            item.setToolTip(
                f"{entry.title}\n"
                f"Чат: {entry.deepseek_chat_url or '(по умолчанию)'}"
            )

    # ========================================================
    # ЛОРБУК: ТАБЛИЦА
    # ========================================================

    def _refresh_lore_table(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            self.lore_table.setRowCount(0)
            return

        self.lore_table.setRowCount(len(entry.lore_characters))
        for row, c in enumerate(entry.lore_characters):
            self.lore_table.setItem(row, 0, QTableWidgetItem(c.first_name))
            self.lore_table.setItem(row, 1, QTableWidgetItem(c.last_name))
            self.lore_table.setItem(row, 2, QTableWidgetItem(c.birth_date or "—"))
            self.lore_table.setItem(row, 3, QTableWidgetItem(_gender_label(c.gender)))

            pc_item = QTableWidgetItem("✓" if c.is_player_character else "")
            pc_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.lore_table.setItem(row, 4, pc_item)

            notes_item = QTableWidgetItem(_shorten(c.notes, 60))
            notes_item.setToolTip(c.notes)
            self.lore_table.setItem(row, 5, notes_item)

    def _on_add_lore_character(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            return

        dlg = LoreCharacterDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        character = dlg.get_character()
        if not character.full_name:
            return
        if entry.find_character(character.full_name) is not None:
            QMessageBox.warning(self, "Персонаж", "Персонаж с таким именем уже есть в лорбуке.")
            return

        entry.lore_characters.append(character)
        self._refresh_lore_table()
        self._mark_dirty()

    def _on_edit_lore_character(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            return
        row = self.lore_table.currentRow()
        if row < 0 or row >= len(entry.lore_characters):
            QMessageBox.information(self, "Персонаж", "Выберите персонажа в таблице.")
            return

        old = entry.lore_characters[row]
        old_name = old.full_name

        dlg = LoreCharacterDialog(old, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new = dlg.get_character()
        if new.full_name != old_name:
            existing = entry.find_character(new.full_name)
            if existing is not None:
                QMessageBox.warning(self, "Персонаж", "Персонаж с таким именем уже есть.")
                return

        entry.lore_characters[row] = new
        self._refresh_lore_table()
        self._mark_dirty()

    def _on_delete_lore_character(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            return
        row = self.lore_table.currentRow()
        if row < 0 or row >= len(entry.lore_characters):
            QMessageBox.information(self, "Персонаж", "Выберите персонажа в таблице.")
            return

        c = entry.lore_characters[row]
        reply = QMessageBox.question(
            self,
            "Удалить персонажа",
            f"Удалить «{c.full_name}» из лорбука?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        del entry.lore_characters[row]
        self._refresh_lore_table()
        self._mark_dirty()

    # ========================================================
    # СЮЖЕТ: ТАБЛИЦА ЗАМЕТОК
    # ========================================================

    def _refresh_story_table(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            self.story_table.setRowCount(0)
            return

        self.story_table.setRowCount(len(entry.story_notes))
        for row, n in enumerate(entry.story_notes):
            self.story_table.setItem(row, 0, QTableWidgetItem(n.title))
            preview = _shorten(n.body, 80)
            body_item = QTableWidgetItem(preview)
            body_item.setToolTip(n.body[:4000])
            self.story_table.setItem(row, 1, body_item)

    def _on_add_story_note(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            return

        dlg = StoryNoteDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        note = dlg.get_note()
        if not note.title:
            return
        if any(n.title == note.title for n in entry.story_notes):
            QMessageBox.warning(self, "Заметка", "Заметка с таким названием уже есть.")
            return

        entry.story_notes.append(note)
        self._refresh_story_table()
        self._mark_dirty()

    def _on_edit_story_note(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            return
        row = self.story_table.currentRow()
        if row < 0 or row >= len(entry.story_notes):
            QMessageBox.information(self, "Заметка", "Выберите заметку в таблице.")
            return

        old = entry.story_notes[row]
        dlg = StoryNoteDialog(old, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new = dlg.get_note()
        if new.title != old.title and any(n.title == new.title for n in entry.story_notes):
            QMessageBox.warning(self, "Заметка", "Заметка с таким названием уже есть.")
            return

        entry.story_notes[row] = new
        self._refresh_story_table()
        self._mark_dirty()

    def _on_delete_story_note(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            return
        row = self.story_table.currentRow()
        if row < 0 or row >= len(entry.story_notes):
            QMessageBox.information(self, "Заметка", "Выберите заметку в таблице.")
            return

        n = entry.story_notes[row]
        reply = QMessageBox.question(
            self,
            "Удалить заметку",
            f"Удалить «{n.title or 'без названия'}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        del entry.story_notes[row]
        self._refresh_story_table()
        self._mark_dirty()

    # ========================================================
    # ПРЕВЬЮ
    # ========================================================

    def _refresh_preview(self) -> None:
        entry = self._entry_by_id(self._current_id) if self._current_id else None
        if entry is None:
            self.preview_edit.clear()
            return
        self._flush_form_to_entry()
        self.preview_edit.setPlainText(entry.compile_dump())

    def _copy_preview_to_clipboard(self) -> None:
        text = self.preview_edit.toPlainText()
        if not text:
            self._refresh_preview()
            text = self.preview_edit.toPlainText()
        if not text:
            return
        QApplication.clipboard().setText(text)
        QMessageBox.information(self, "Скопировано", "Дамп скопирован в буфер обмена.")

    # ========================================================
    # ОБРАБОТЧИКИ ФОРМЫ
    # ========================================================

    def _on_item_changed(self, current: QListWidgetItem | None, _previous) -> None:
        if self._loading_form or self._rebuilding_list:
            return
        if not self._confirm_discard_if_dirty():
            self.list_widget.blockSignals(True)
            for i in range(self.list_widget.count()):
                item = self.list_widget.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == self._current_id:
                    self.list_widget.setCurrentRow(i)
                    break
            self.list_widget.blockSignals(False)
            return

        self._flush_form_to_entry()
        self._current_id = current.data(Qt.ItemDataRole.UserRole) if current else None
        self._load_form_for_current()

    def _on_form_edited(self) -> None:
        if self._loading_form:
            return
        self._mark_dirty()
        self._flush_form_to_entry()
        self._update_counters()

    def _update_counters(self) -> None:
        warn_len = len(self.warning_edit.toPlainText())
        self.warning_counter.setText(f"{warn_len} симв.")

    def _mark_dirty(self) -> None:
        self._dirty = True
        self._update_dirty_badge()

    def _update_dirty_badge(self) -> None:
        self.dirty_badge.setText("● Есть несохранённые изменения" if self._dirty else "")

    # ========================================================
    # CRUD СЕТТИНГОВ
    # ========================================================

    def _confirm_discard_if_dirty(self) -> bool:
        if not self._dirty:
            return True
        reply = QMessageBox.question(
            self,
            "Несохранённые изменения",
            "Отменить правки текущего сеттинга?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._restore_current_from_snapshot()
            self._dirty = False
            self._update_dirty_badge()
            return True
        return False

    def _restore_current_from_snapshot(self) -> None:
        if not self._current_id:
            return
        snap = self._form_snapshots.get(self._current_id)
        entry = self._entry_by_id(self._current_id)
        if snap is None or entry is None:
            return
        entry.title = snap.title
        entry.deepseek_chat_url = snap.deepseek_chat_url
        entry.warning_prompt = snap.warning_prompt
        entry.lore_characters = deepcopy(snap.lore_characters)
        entry.story_notes = deepcopy(snap.story_notes)
        self._load_form_for_current()

    def _add_entry(self) -> None:
        if not self._confirm_discard_if_dirty():
            return
        self._flush_form_to_entry()
        base = "Новый сеттинг"
        name = base
        n = 1
        titles = {e.title for e in self._entries}
        while name in titles:
            n += 1
            name = f"{base} {n}"
        entry = SettingEntry(title=name)
        self._entries.append(entry)
        self._mark_dirty()
        self._rebuild_list(select_id=entry.entry_id)

    def _duplicate_entry(self) -> None:
        if not self._current_id:
            return
        self._flush_form_to_entry()
        source = self._entry_by_id(self._current_id)
        if source is None:
            return
        copy = SettingEntry(
            title=f"{source.title} (копия)",
            deepseek_chat_url=source.deepseek_chat_url,
            warning_prompt=source.warning_prompt,
            lore_characters=deepcopy(source.lore_characters),
            story_aspects=list(source.story_aspects),
        )
        titles = {e.title for e in self._entries}
        while copy.title in titles:
            copy.title += " *"
        self._entries.append(copy)
        self._mark_dirty()
        self._rebuild_list(select_id=copy.entry_id)

    def _delete_entry(self) -> None:
        if not self._current_id or len(self._entries) <= 1:
            QMessageBox.information(self, "Удаление", "Нельзя удалить последний сеттинг.")
            return
        entry = self._entry_by_id(self._current_id)
        if entry is None:
            return
        reply = QMessageBox.question(
            self,
            "Удалить сеттинг",
            f"Удалить «{entry.title}»?\n\nДанные персонажей и заметок в файлах останутся.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._entries = [e for e in self._entries if e.entry_id != self._current_id]
        self._current_id = None
        self._mark_dirty()
        self._rebuild_list(select_first=True)

    def _on_save(self) -> None:
        self.try_save()

    def _on_cancel(self) -> None:
        if self._dirty:
            if not self._confirm_discard_if_dirty():
                return
        parent = self.parent()
        while parent is not None:
            if isinstance(parent, QDialog):
                parent.reject()
                return
            parent = parent.parent()


class SettingsManagerDialog(QDialog):
    """Отдельное окно управления RP-сеттингами."""

    saved = Signal()
    current_setting_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SettingsManagerDialog")
        self.setWindowTitle("Сеттинги")
        self.resize(1040, 680)
        self.setMinimumSize(880, 560)
        self.setStyleSheet(SETTINGS_DIALOG_QSS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._widget = SettingsManagerWidget(self, embedded=False)
        self._widget.saved.connect(self.saved.emit)
        self._widget.current_setting_changed.connect(self.current_setting_changed.emit)
        layout.addWidget(self._widget)

    def closeEvent(self, event) -> None:
        if self._widget.is_dirty():
            if not self._widget.confirm_discard_if_dirty():
                event.ignore()
                return
        super().closeEvent(event)