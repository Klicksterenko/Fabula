from __future__ import annotations

import qtawesome as qta
from typing import Optional

from PySide6.QtCore import QTimer, Signal, Qt, QSize, QObject, QEvent
from PySide6.QtGui import QTextCursor, QKeyEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QTabWidget,
    QVBoxLayout,
    QWidget, QToolButton, QHBoxLayout, QMessageBox,
)

from rpformatter.core.stores.app_preferences_store import AppPreferences
from rpformatter.core.stores.tab_drafts_store import TabDraftsStore
from rpformatter.features.editor.ui.tabs.tab_manager import TabManager

from rpformatter.features.editor.domain import formatting
from rpformatter.features.editor.ui.actions import (
    insert_action,
    insert_advanced_speech,
    insert_ooc,
    insert_quote,
    insert_speech,
)
from rpformatter.features.history import add_to_history, show_history_dialog
from rpformatter.shared import shortcuts
from rpformatter.features.editor.ui.widgets.find_replace_bar import FindReplaceBar
from rpformatter.features.editor.ui.popups.notes_popup import NotesPopup
from rpformatter.features.editor.ui.widgets.toolbar import EditorToolbar
from rpformatter.app.theme import EDITOR_QSS
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.templates_store import TemplatesStore
from rpformatter.features.templates.ui.templates_popup import TemplatesPopup
from rpformatter.features.editor.ui.popups.translator_popup import TranslatorPopup


class OutputEditor(QWidget):
    """Виджет редактора RP-текста с поддержкой вкладок и инструментов."""

    # Сигналы для внешнего взаимодействия
    tabs_changed = Signal()
    active_tab_changed = Signal(str)  # tab_id
    tab_renamed = Signal(str, str)  # tab_id, new_title
    send_to_deepseek_requested = Signal(str)  # final_text
    notes_requested = Signal()
    editor_font_size_changed = Signal(int)

    def __init__(
            self,
            parent: Optional[QWidget] = None,
            history_store=None,
            tabs_store: Optional[TabDraftsStore] = None,
            characters_store: Optional[CharactersStore] = None,
            shortcut_center: shortcuts.ShortcutCenter | None = None,
    ):
        super().__init__(parent)

        self.history_store = history_store
        self.tabs_store = tabs_store or TabDraftsStore()
        self.characters_store = characters_store
        self._shortcut_center = shortcut_center

        # Контекстные данные (персонаж, мета, предупреждение)
        self.current_character: str = ""
        self.warning_prompt: str = ""

        # Шаблоны
        self.templates_store = TemplatesStore()
        self._current_prompt_key = ""
        self._templates_popup = None
        self._translator_popup = None

        # Флаги и таймер для автоформатирования
        self._autofmt_in_progress = False
        self._pending_autofmt_tab_id = ""

        self._autofmt_timer = QTimer(self)
        self._autofmt_timer.setSingleShot(True)
        self._autofmt_timer.setInterval(120)
        self._autofmt_timer.timeout.connect(self._normalize_paragraph_gaps)

        self._app_prefs = AppPreferences()

        # Строим UI
        self._setup_ui()

        # Загружаем сохранённые вкладки
        self.tab_manager.load_initial_tabs()
        self._refresh_toolbar_state()

    def apply_preferences(self, prefs: AppPreferences, *, update_toolbar_defaults: bool = False) -> None:
        """Применяет настройки редактора: звук, шрифт, чекбоксы, автоформат."""
        self._app_prefs = prefs.clamp()
        self.tab_manager.apply_preferences(self._app_prefs)
        if update_toolbar_defaults:
            if self.warning_checkbox:
                self.warning_checkbox.setChecked(self._app_prefs.default_warning_checked)

    def _setup_ui(self) -> None:
        """Инициализация пользовательского интерфейса."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Виджет вкладок
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabBar().setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.installEventFilter(self)
        layout.addWidget(self.tabs, stretch=1)

        self._find_bar = FindReplaceBar(self)
        self._find_bar.set_anchor(self.tabs)

        # Менеджер вкладок
        self.tab_manager = TabManager(self.tabs, self.tabs_store, parent=self)
        self._connect_tab_manager_signals()

        # Кнопка "+" в углу (переопределяем corner widget)
        self.tabs.setCornerWidget(self._create_tool_buttons(), Qt.Corner.TopRightCorner)

        # Панель инструментов
        self._toolbar = EditorToolbar(
            callbacks={
                "action": self.insert_action,
                "speech": self.insert_speech,
                "adv_speech": self.insert_advanced_speech,
                "ooc": self.insert_ooc,
                "quote": self.insert_quote,
                "history": self.show_history,
                "build": self.build_final,
                "build_send": self.build_and_send,
                "template": self.show_templates_popup,
                "translate": self.show_translator_popup,
            },
            parent=self,
        )
        layout.addWidget(self._toolbar)

        # Создаём попап один раз и переиспользуем
        self._notes_popup = NotesPopup(self.tabs_store, parent=self)
        self._notes_popup.open_requested.connect(self._open_note_from_popup)
        self._notes_popup.delete_requested.connect(self._delete_note_from_popup)
        self.notes_requested.connect(self._show_notes_popup)

        # Сохраняем ссылки на чекбоксы для удобства
        self.rules_checkbox = self._toolbar.rules_checkbox
        self.warning_checkbox = self._toolbar.warning_checkbox

        # Горячие клавиши
        editor_callbacks = {
            "new_tab": self.new_tab,
            "close_tab": self.close_current_tab,
            "next_tab": self.next_tab,
            "prev_tab": self.prev_tab,
            "action": self.insert_action,
            "speech": self.insert_speech,
            "adv_speech": self.insert_advanced_speech,
            "quote": self.insert_quote,
            "ooc": self.insert_ooc,
            "history": self.show_history,
            "build": self.build_final,
            "build_send": self.build_and_send,
            "notes_search": self._show_notes_popup,
            "find": self._show_find_bar,
            "template": self.show_templates_popup,
            "translate": self.show_translator_popup,
        }
        if self._shortcut_center is None:
            self._shortcut_center = shortcuts.ShortcutCenter()
        self._shortcut_center.bind_group("editor", self, editor_callbacks)

        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if widget is not None:
                self._register_editor_shortcuts(widget)

    def _register_editor_shortcuts(self, editor) -> None:
        from rpformatter.features.editor.ui.widgets.smart_text_edit import SmartTextEdit

        if not isinstance(editor, SmartTextEdit):
            return
        self._shortcut_center.register_text_edit_bridge(
            editor,
            {
                "find": self._show_find_bar,
            },
            self,
        )

    def _show_find_bar(self) -> None:
        editor = self.tab_manager.active_editor()
        if editor is None:
            return
        self._find_bar.set_editor(editor)
        if self._find_bar.is_active():
            self._find_bar.find_edit.setFocus()
            self._find_bar.find_edit.selectAll()
        else:
            self._find_bar.show_find()

    def _sync_find_bar_editor(self) -> None:
        if not self._find_bar.is_active():
            return
        editor = self.tab_manager.active_editor()
        self._find_bar.set_editor(editor)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.tabs and event.type() == QEvent.Type.KeyPress:
            key_event = QKeyEvent(event)
            if key_event.matches(QKeySequence.StandardKey.NextChild):  # Ctrl+Tab
                self.next_tab()
                return True
            if key_event.matches(QKeySequence.StandardKey.PreviousChild):  # Ctrl+Shift+Tab
                self.prev_tab()
                return True
        return super().eventFilter(watched, event)

    def _create_tool_buttons(self) -> QWidget:
        plus_btn = QToolButton()
        plus_btn.setIcon(qta.icon('fa5s.plus', color='#d4d4d4'))
        plus_btn.setIconSize(QSize(16, 16))
        plus_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        plus_btn.setObjectName("rp_sidebar_btn")
        plus_btn.setToolTip("Новая заметка (Ctrl+T)")
        plus_btn.setStyleSheet(EDITOR_QSS)
        plus_btn.clicked.connect(self.new_tab)

        notes_btn = QToolButton()
        notes_btn.setIcon(qta.icon('fa5s.search', color='#d4d4d4'))
        notes_btn.setIconSize(QSize(16, 16))
        notes_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        notes_btn.setObjectName("rp_sidebar_btn")
        notes_btn.setToolTip("Заметки (Поиск)")
        notes_btn.clicked.connect(self.notes_requested.emit)

        container = QWidget()
        container_layout = QHBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(4)
        container_layout.setAlignment(Qt.AlignVCenter | Qt.AlignRight)
        container_layout.addWidget(plus_btn)
        container_layout.addWidget(notes_btn)
        return container

    def _connect_tab_manager_signals(self) -> None:
        """Проксирует сигналы TabManager наружу и подключает внутренние обработчики."""
        self.tab_manager.tabs_changed.connect(self.tabs_changed.emit)
        self.tab_manager.active_tab_changed.connect(self.active_tab_changed.emit)
        self.tab_manager.tab_renamed.connect(self.tab_renamed.emit)

        self.tab_manager.text_updated.connect(self._on_tab_text_updated)
        self.tab_manager.active_tab_changed.connect(self._on_active_tab_changed)
        self.tab_manager.editor_created.connect(self._register_editor_shortcuts)
        self.tab_manager.editor_font_size_changed.connect(self.editor_font_size_changed.emit)

        # Переопределяем обработчик двойного клика для переименования
        self.tabs.tabBarDoubleClicked.connect(self._rename_tab_at)

    # ----------------------------------------------------------------------
    # Публичные методы (контекст, история)
    # ----------------------------------------------------------------------
    def set_context(self, current_character: str, warning_prompt: str) -> None:
        self.current_character = current_character or ""
        self.warning_prompt = warning_prompt

    def set_tabs_store(self, new_store: TabDraftsStore) -> None:
        """Заменяет хранилище заметок и обновляет все связанные компоненты."""
        self.tabs_store = new_store
        self.tab_manager.reload_from_store(new_store)
        self._notes_popup.set_tabs_store(new_store)

    def set_prompt_key(self, prompt_key: str) -> None:
        """Устанавливает ключ текущего промпта (для доступа к персонажам)."""
        self._current_prompt_key = prompt_key
        if self._templates_popup:
            self._templates_popup.set_prompt_key(prompt_key)

    def show_translator_popup(self) -> None:
        """Открывает панель переводчика."""
        editor = self.tab_manager.active_editor()
        if not editor:
            return
        if self._translator_popup is None:
            self._translator_popup = TranslatorPopup(
                parent=self,
                shortcut_center=self._shortcut_center,
            )
        self._translator_popup.set_editor(editor)
        self._translator_popup.show()
        self._translator_popup.raise_()
        self._translator_popup.activateWindow()

    def show_templates_popup(self) -> None:
        """Открывает попап с шаблонами."""
        if not self.characters_store:
            QMessageBox.warning(self, "Ошибка", "Хранилище персонажей не доступно.")
            return
        editor = self.tab_manager.active_editor()
        if not editor:
            return
        if self._templates_popup is None:
            self._templates_popup = TemplatesPopup(
                self.characters_store, self.templates_store, parent=self
            )
            # один раз устанавливаем промпт-ключ, если он уже известен
            if self._current_prompt_key:
                self._templates_popup.set_prompt_key(self._current_prompt_key)
        self._templates_popup.set_editor(editor)
        self._templates_popup.show()
        self._templates_popup.raise_()
        self._templates_popup.activateWindow()

    # ----------------------------------------------------------------------
    # Вставка текста (делегируется в actions)
    # ----------------------------------------------------------------------
    def insert_action(self) -> None:
        editor = self.tab_manager.active_editor()
        if editor:
            insert_action(editor, self.current_character)

    def insert_speech(self) -> None:
        editor = self.tab_manager.active_editor()
        if editor:
            insert_speech(editor, self.current_character)

    def insert_advanced_speech(self) -> None:
        editor = self.tab_manager.active_editor()
        if editor:
            insert_advanced_speech(editor, self.current_character)

    def insert_ooc(self) -> None:
        editor = self.tab_manager.active_editor()
        if editor:
            insert_ooc(editor)

    def insert_quote(self) -> None:
        editor = self.tab_manager.active_editor()
        if editor:
            insert_quote(editor)

    # ----------------------------------------------------------------------
    # Сборка и отправка
    # ----------------------------------------------------------------------
    def build_and_send(self) -> None:
        """Собрать текст, скопировать в буфер и отправить в DeepSeek."""
        self.build_final()

        editor = self.tab_manager.active_editor()
        if editor is None:
            return
        text = editor.toPlainText().strip()
        if not text:
            return

        self.send_to_deepseek_requested.emit(text)
        editor.clear()

    def build_final(self) -> None:
        """Применяет типографику, добавляет правила/предупреждение, копирует в буфер."""
        editor = self.tab_manager.active_editor()
        if editor is None:
            return
        # Работает только для вкладки "Редактор"
        if not self.tab_manager.is_editor_tab():
            return

        raw = editor.toPlainText().rstrip()
        if not raw:
            return

        final = formatting.apply_typography(
            raw_text=raw,
            warning_enabled=self.warning_checkbox.isChecked(),
            warning_prompt=self.warning_prompt,
            typography_enabled=self._app_prefs.typography_on_build,
            typography_options=self._app_prefs.typography,
        )

        add_to_history(self.history_store, final)

        editor.setPlainText(final)
        editor.selectAll()
        QApplication.clipboard().setText(final)

    # ----------------------------------------------------------------------
    # История
    # ----------------------------------------------------------------------
    def show_history(self) -> None:
        editor = self.tab_manager.active_editor()
        if editor:
            show_history_dialog(self, self.history_store, editor)

    # ----------------------------------------------------------------------
    # Управление вкладками (делегируется TabManager)
    # ----------------------------------------------------------------------
    def new_tab(self) -> None:
        self.tab_manager.create_new_tab()

    def close_current_tab(self) -> None:
        idx = self.tabs.currentIndex()
        if idx >= 0:
            self.tab_manager.close_tab(idx)

    def next_tab(self) -> None:
        count = self.tabs.count()
        if count > 1:
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + 1) % count)

    def prev_tab(self) -> None:
        count = self.tabs.count()
        if count > 1:
            self.tabs.setCurrentIndex((self.tabs.currentIndex() - 1 + count) % count)

    def open_tab(self, tab_id: str) -> bool:
        return self.tab_manager.open_tab(tab_id)

    def delete_note(self, tab_id: str) -> bool:
        return self.tab_manager.delete_tab_permanently(tab_id)

    def _show_notes_popup(self) -> None:
        """Показывает попап с заметками под кнопкой."""
        # Обновляем список перед показом
        self._notes_popup.refresh()
        self._notes_popup.show_centered()

    def _open_note_from_popup(self, tab_id: str) -> None:
        """Открыть заметку по двойному клику или кнопке в попапе."""
        self.open_tab(tab_id)

    def _delete_note_from_popup(self, tab_id: str) -> None:
        """Удалить заметку и, если она была открыта, закрыть вкладку."""
        self.delete_note(tab_id)
        self._notes_popup.refresh()

    # ----------------------------------------------------------------------
    # Приватные методы (автоформатирование, обновление UI)
    # ----------------------------------------------------------------------
    def _on_tab_text_updated(self, tab_id: str, text: str) -> None:
        """Вызывается при изменении текста в любой вкладке."""
        if self._autofmt_in_progress or not self._app_prefs.auto_normalize_paragraphs:
            return
        if "\n\n\n" in text:
            self._pending_autofmt_tab_id = tab_id
            self._autofmt_timer.start()

    def _normalize_paragraph_gaps(self) -> None:
        """Нормализует тройные и более переносы строк в активной вкладке."""
        if self._autofmt_in_progress:
            return

        editor = self.tab_manager.active_editor()
        if editor is None:
            return
        if self.tab_manager.tab_id_from_widget(editor) != self._pending_autofmt_tab_id:
            return

        original = editor.toPlainText()
        cursor_pos = editor.textCursor().position()

        normalized, new_pos = formatting.normalize_paragraph_gaps(original, cursor_pos)
        if normalized == original:
            return

        self._autofmt_in_progress = True
        try:
            cursor = editor.textCursor()
            cursor.beginEditBlock()
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.insertText(normalized)
            cursor.endEditBlock()

            cursor = editor.textCursor()
            cursor.setPosition(min(new_pos, len(normalized)))
            editor.setTextCursor(cursor)
        finally:
            self._autofmt_in_progress = False

    def _on_active_tab_changed(self) -> None:
        """Обновляет состояние тулбара при смене вкладки."""
        self._sync_find_bar_editor()
        self._refresh_toolbar_state()

    def _refresh_toolbar_state(self) -> None:
        """Показывает/скрывает элементы тулбара в зависимости от типа вкладки."""
        is_editor = self.tab_manager.is_editor_tab()
        self._toolbar.set_editor_mode_active(is_editor)

    def _rename_tab_at(self, index: int) -> None:
        """Обработчик двойного клика по заголовку вкладки."""
        if index < 0:
            return
        if self.tab_manager.is_editor_tab(index):
            return

        old_title = self.tabs.tabText(index)
        new_title, ok = QInputDialog.getText(
            self, "Переименовать вкладку", "Имя:", text=old_title
        )
        if not ok:
            return

        new_title = (new_title or "").strip()
        if not new_title or new_title == old_title:
            return

        self.tab_manager.rename_tab(index, new_title)
