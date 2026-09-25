from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
    QTabWidget, QVBoxLayout, QWidget,
)

from rpformatter.app.theme import SETTINGS_DIALOG_QSS, apply_panel_ui_fonts
from rpformatter.core.stores.settings_prompts_store import SettingEntry, SettingsPromptsStore
from rpformatter.shared.ui.helpers import field_hint, icon_button, section_title
from .lore_section import LoreSection
from .story_section import StorySection


class SettingsManagerWidget(QWidget):
    """Редактор сеттингов: список слева, табы справа."""

    saved = Signal()
    current_setting_changed = Signal(str)

    def __init__(
            self,
            parent: QWidget | None = None,
            *,
            embedded: bool = False,
            initial_prompt_key: str | None = None,
    ) -> None:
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

        initial_id = self._find_id_by_title(initial_prompt_key) if initial_prompt_key else None
        self._rebuild_list(select_first=(initial_id is None), select_id=initial_id)

    # ---------------------------------------------------------- публичное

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
        if current and current.title:
            self.current_setting_changed.emit(current.title)

        if not self._embedded:
            QMessageBox.information(self, "Сохранено", "Сеттинги обновлены.")
        return True

    def confirm_discard_if_dirty(self) -> bool:
        return self._confirm_discard_if_dirty()

    # ---------------------------------------------------------- UI

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(*((8, 4, 8, 4) if self._embedded else (20, 18, 20, 16)))
        root.setSpacing(8 if self._embedded else 14)

        if not self._embedded:
            header = QHBoxLayout()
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
        else:
            self.dirty_badge = QLabel("")
            self.dirty_badge.setObjectName("DialogSubtitle")
            self.dirty_badge.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            root.addWidget(self.dirty_badge)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_sidebar())
        splitter.addWidget(self._build_form_pane())
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([250, 750])
        root.addWidget(splitter, stretch=1)

        if not self._embedded:
            root.addLayout(self._build_footer())

        self._set_form_enabled(False)

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("SettingsSidebar")
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        layout.addWidget(QLabel("Список сеттингов"))
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("SettingsList")
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        layout.addWidget(self.list_widget, stretch=1)

        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.add_btn = icon_button("fa5s.plus", "Новый сеттинг", self._add_entry)
        self.dup_btn = icon_button("fa5s.copy", "Дублировать", self._duplicate_entry)
        self.del_btn = icon_button("fa5s.trash-alt", "Удалить", self._delete_entry, danger=True)
        for btn in (self.add_btn, self.dup_btn, self.del_btn):
            tools.addWidget(btn)
        tools.addStretch(1)
        layout.addLayout(tools)

        layout.addWidget(section_title("URL чата по умолчанию"))
        self.default_url_edit = QLineEdit()
        self.default_url_edit.setPlaceholderText("https://chat.deepseek.com/")
        self.default_url_edit.setText(self._default_chat_url)
        self.default_url_edit.textChanged.connect(self._mark_dirty)
        layout.addWidget(self.default_url_edit)

        path_hint = field_hint(f"Файл: {self._store.path}")
        layout.addWidget(path_hint)
        return sidebar

    def _build_form_pane(self) -> QWidget:
        pane = QWidget()
        pane.setObjectName("SettingsFormPane")
        outer = QVBoxLayout(pane)
        outer.setContentsMargins(12, 8, 8, 8)
        outer.setSpacing(8)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        outer.addWidget(self.tabs, stretch=1)

        self.tabs.addTab(self._build_main_tab(), "Основное")

        self.lore_section = LoreSection()
        self.lore_section.changed.connect(self._mark_dirty)
        self.tabs.addTab(self.lore_section, "Персонажи")

        self.story_section = StorySection()
        self.story_section.changed.connect(self._mark_dirty)
        self.tabs.addTab(self.story_section, "Сюжет")

        self.tabs.addTab(self._build_warning_tab(), "Warning")
        self.tabs.addTab(self._build_preview_tab(), "Превью")

        self.empty_state = QLabel("Выберите сеттинг слева или создайте новый кнопкой «+»")
        self.empty_state.setObjectName("DialogSubtitle")
        self.empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.empty_state)
        self.empty_state.hide()
        return pane

    def _build_main_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        layout.addWidget(section_title("Название сеттинга"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Например, «Острые Козырьки»")
        self.title_edit.textChanged.connect(self._on_form_edited)
        layout.addWidget(self.title_edit)
        layout.addWidget(field_hint("Отображается в выпадающем списке редактора"))

        layout.addSpacing(8)

        layout.addWidget(section_title("Чат DeepSeek"))
        self.chat_url_edit = QLineEdit()
        self.chat_url_edit.setPlaceholderText("Ссылка на чат DeepSeek для этого сеттинга")
        self.chat_url_edit.textChanged.connect(self._on_form_edited)
        layout.addWidget(self.chat_url_edit)
        layout.addWidget(field_hint("Пусто — используется URL по умолчанию из левой панели"))

        layout.addStretch(1)
        return tab

    def _build_warning_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(section_title("Предупреждение (warning)"))
        header.addStretch(1)
        self.warning_counter = QLabel("0 симв.")
        self.warning_counter.setObjectName("CharCounter")
        header.addWidget(self.warning_counter)
        layout.addLayout(header)

        layout.addWidget(field_hint(
            "Инструкции, о которых ИИ постоянно забывает в этой ролевой игре."
        ))

        self.warning_edit = QPlainTextEdit()
        self.warning_edit.setPlaceholderText(
            "Например: персонажи не существуют, чтобы игроку было комфортно."
        )
        self.warning_edit.textChanged.connect(self._on_form_edited)
        self.warning_edit.textChanged.connect(self._update_counters)
        layout.addWidget(self.warning_edit, stretch=1)
        return tab

    def _build_preview_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(section_title("Итоговый дамп"))
        header.addStretch(1)

        refresh_btn = QPushButton("Обновить")
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self._refresh_preview)
        header.addWidget(refresh_btn)

        copy_btn = QPushButton("Копировать")
        copy_btn.setObjectName("PrimaryButton")
        copy_btn.clicked.connect(self._copy_preview_to_clipboard)
        header.addWidget(copy_btn)
        layout.addLayout(header)

        layout.addWidget(field_hint("Итоговый текст: этот блок пойдёт в промпт DeepSeek."))

        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setPlaceholderText("Нажмите «Обновить», чтобы собрать дамп.")
        layout.addWidget(self.preview_edit, stretch=1)
        return tab

    def _build_footer(self) -> QHBoxLayout:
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
        return footer

    # ---------------------------------------------------------- данные

    def _entry_by_id(self, entry_id: str | None) -> SettingEntry | None:
        if not entry_id:
            return None
        for entry in self._entries:
            if entry.entry_id == entry_id:
                return entry
        return None

    def _find_id_by_title(self, title: str | None) -> str | None:
        if not title:
            return None
        for entry in self._entries:
            if entry.title == title:
                return entry.entry_id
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
                f"{entry.title}\nЧат: {entry.deepseek_chat_url or '(по умолчанию)'}"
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
                self.dup_btn,
                self.del_btn,
        ):
            widget.setEnabled(enabled)
        self.lore_section.setEnabled(enabled)
        self.story_section.setEnabled(enabled)
        self.empty_state.setVisible(not enabled)

    def _load_form_for_current(self) -> None:
        self._loading_form = True
        entry = self._entry_by_id(self._current_id)
        if entry is None:
            self.title_edit.clear()
            self.chat_url_edit.clear()
            self.warning_edit.clear()
            self.preview_edit.clear()
            self.lore_section.set_entry(None)
            self.story_section.set_entry(None)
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
        self.lore_section.set_entry(entry)
        self.story_section.set_entry(entry)
        self._loading_form = False
        self._update_counters()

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
                f"{entry.title}\nЧат: {entry.deepseek_chat_url or '(по умолчанию)'}"
            )

    # ---------------------------------------------------------- превью

    def _refresh_preview(self) -> None:
        entry = self._entry_by_id(self._current_id)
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

    # ---------------------------------------------------------- служебное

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
        self.warning_counter.setText(f"{len(self.warning_edit.toPlainText())} симв.")

    def _mark_dirty(self) -> None:
        self._dirty = True
        self._update_dirty_badge()

    def _update_dirty_badge(self) -> None:
        self.dirty_badge.setText("● Есть несохранённые изменения" if self._dirty else "")

    # ---------------------------------------------------------- CRUD сеттингов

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
        if self._dirty and not self._confirm_discard_if_dirty():
            return
        parent = self.parent()
        while parent is not None:
            if isinstance(parent, QDialog):
                parent.reject()
                return
            parent = parent.parent()
