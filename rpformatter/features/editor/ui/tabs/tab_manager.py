from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal, QObject
from PySide6.QtWidgets import (
    QTabBar,
    QTabWidget,
    QTextEdit,
)

from rpformatter.core.stores.app_preferences_store import AppPreferences
from rpformatter.core.stores.tab_drafts_store import TabDraftsStore
from rpformatter.features.editor.ui.widgets.smart_text_edit import SmartTextEdit
from rpformatter.features.editor.ui.widgets.smart_text_edit.highlighter import RPSyntaxHighlighter
from rpformatter.app.theme import EDITOR_QSS, ui_font


class TabManager(QObject):
    """
    Управляет вкладками редактора, хранилищем черновиков и синхронизацией между ними.
    """

    # Сигналы для оповещения внешнего виджета об изменениях
    tabs_changed = Signal()
    active_tab_changed = Signal(str)   # tab_id
    tab_renamed = Signal(str, str)     # tab_id, new_title
    text_updated = Signal(str, str)    # tab_id, new_text
    editor_created = Signal(object)    # SmartTextEdit
    editor_font_size_changed = Signal(int)

    def __init__(
        self,
        tab_widget: QTabWidget,
        store: TabDraftsStore,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self._tabs = tab_widget
        self._store = store
        self._highlighters: dict[str, RPSyntaxHighlighter] = {}

        # Подключаем сигналы QTabWidget к обработчикам
        self._tabs.currentChanged.connect(self._on_current_changed)
        self._tabs.tabCloseRequested.connect(self._on_close_requested)
        self._tabs.tabBarDoubleClicked.connect(self._on_double_click)

    # ----------------------------------------------------------------------
    # Публичные методы для работы с вкладками
    # ----------------------------------------------------------------------

    def load_initial_tabs(self) -> None:
        """Загружает сохранённые вкладки из хранилища и отображает их."""
        self._tabs.clear()
        self._store.ensure_initial_tab()
        open_tabs = self._store.list_open()

        for tab in open_tabs:
            editor = self._create_editor_widget(tab.tab_id, tab.text)
            self._tabs.addTab(editor, tab.title)

        self._refresh_close_buttons()

        if not open_tabs:
            self.create_new_tab()
            return

        # Восстанавливаем активную вкладку
        current_id = self._store.current_tab_id
        for i in range(self._tabs.count()):
            if self._tab_id_from_index(i) == current_id:
                self._tabs.setCurrentIndex(i)
                break

    def create_new_tab(self) -> str:
        """Создаёт новую вкладку, добавляет её в интерфейс и хранилище."""
        tab_id = self._store.create_tab()
        tab = self._store.get_tab(tab_id)
        if tab is None:
            return ""
        editor = self._create_editor_widget(tab_id, tab.text)
        idx = self._tabs.addTab(editor, tab.title)
        self._tabs.setCurrentIndex(idx)
        editor.setFocus()
        self.tabs_changed.emit()
        return tab_id

    def close_tab(self, index: int) -> bool:
        """Закрывает вкладку по индексу (кроме редакторской)."""
        if self._is_editor_tab_index(index):
            return False
        tab_id = self._tab_id_from_index(index)
        if tab_id:
            self._store.close_tab(tab_id)
        self._tabs.removeTab(index)
        self.tabs_changed.emit()
        return True

    def rename_tab(self, index: int, new_title: str) -> bool:
        """Переименовывает вкладку по индексу."""
        if self._is_editor_tab_index(index):
            return False
        tab_id = self._tab_id_from_index(index)
        if not tab_id:
            return False
        self._store.rename_tab(tab_id, new_title)
        self._tabs.setTabText(index, new_title)
        self.tab_renamed.emit(tab_id, new_title)
        self.tabs_changed.emit()
        return True

    def open_tab(self, tab_id: str) -> bool:
        """Открывает существующую вкладку по её идентификатору."""
        # Если вкладка уже открыта, просто активируем её
        for i in range(self._tabs.count()):
            if self._tab_id_from_index(i) == tab_id:
                self._tabs.setCurrentIndex(i)
                return True

        if not self._store.open_tab(tab_id):
            return False
        tab = self._store.get_tab(tab_id)
        if tab is None:
            return False
        editor = self._create_editor_widget(tab_id, tab.text)
        idx = self._tabs.addTab(editor, tab.title)
        self._tabs.setCurrentIndex(idx)
        editor.setFocus()
        self._refresh_close_buttons()
        self.tabs_changed.emit()
        return True

    def delete_tab_permanently(self, tab_id: str) -> bool:
        """Удаляет вкладку из хранилища навсегда."""
        if not self._store.delete_tab_permanently(tab_id):
            return False
        # Удаляем виджет вкладки из QTabWidget
        for i in range(self._tabs.count() - 1, -1, -1):
            if self._tab_id_from_index(i) == tab_id:
                self._tabs.removeTab(i)
        self.tabs_changed.emit()
        return True

    def reload_from_store(self, new_store: Optional[TabDraftsStore] = None) -> None:
        """Заменяет хранилище и полностью перезагружает все вкладки."""
        if new_store is not None:
            self._store = new_store
        # Сохраняем текущий активный редактор, но после перезагрузки он изменится
        self.load_initial_tabs()

    def active_editor(self) -> Optional[SmartTextEdit]:
        """Возвращает текущий активный редактор."""
        widget = self._tabs.currentWidget()
        return widget if isinstance(widget, SmartTextEdit) else None

    def tab_id_from_widget(self, widget: QTextEdit | None) -> str:
        """Извлекает идентификатор вкладки из виджета редактора."""
        if widget is None:
            return ""
        return str(getattr(widget, "_tab_id", ""))

    def is_editor_tab(self, index: int = -1) -> bool:
        """Проверяет, является ли вкладка по индексу редакторской (неудаляемой)."""
        idx = index if index >= 0 else self._tabs.currentIndex()
        return self._tab_id_from_index(idx) == self._store.EDITOR_TAB_ID

    def update_tab_text(self, tab_id: str, new_text: str) -> None:
        """Сохраняет текст вкладки в хранилище."""
        self._store.update_text(tab_id, new_text)
        self.text_updated.emit(tab_id, new_text)

    # ----------------------------------------------------------------------
    # Приватные методы
    # ----------------------------------------------------------------------

    def apply_preferences(self, prefs: AppPreferences) -> None:
        """Применяет настройки звука и шрифта ко всем вкладкам редактора."""
        sound_path = self._resolve_sound_path(prefs.typing_sound_path)
        for i in range(self._tabs.count()):
            widget = self._tabs.widget(i)
            if not isinstance(widget, SmartTextEdit):
                continue
            widget.setFont(ui_font(prefs.font_pt_editor))
            widget.set_typing_sound_enabled(prefs.typing_sound_enabled)
            widget.set_typing_sound_volume(prefs.typing_sound_volume)
            widget.set_typing_sound_file(sound_path)

    @staticmethod
    def _resolve_sound_path(path: str) -> str:
        from pathlib import Path

        if path and Path(path).is_file():
            return path
        for candidate in (Path(path), Path.cwd() / path):
            if candidate.is_file():
                return str(candidate)
        return path

    def _create_editor_widget(self, tab_id: str, initial_text: str = "") -> SmartTextEdit:
        """Создаёт и настраивает новый виджет редактора."""
        from rpformatter.app.theme import active_preferences

        prefs = active_preferences()
        editor = SmartTextEdit()
        editor._tab_id = tab_id  # noqa: SLF001
        editor.setObjectName("rp_output")
        editor.setFont(ui_font(prefs.font_pt_editor))
        editor.setPlaceholderText("Здесь будет RP-текст для копирования")
        editor.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        editor.setStyleSheet(EDITOR_QSS)

        sound_path = self._resolve_sound_path(prefs.typing_sound_path)
        editor.set_typing_sound_enabled(prefs.typing_sound_enabled)
        editor.set_typing_sound_volume(prefs.typing_sound_volume)
        editor.set_typing_sound_file(sound_path)

        if initial_text:
            editor.blockSignals(True)
            editor.setPlainText(initial_text)
            editor.blockSignals(False)
            editor._on_typing_pause()

        self._highlighters[tab_id] = RPSyntaxHighlighter(editor.document())

        # Подключаем сигнал изменения текста
        editor.textChanged.connect(
            lambda tid=tab_id, ed=editor: self.update_tab_text(tid, ed.toPlainText())
        )
        editor.font_size_changed.connect(self._on_editor_font_size_changed)
        self.editor_created.emit(editor)

        return editor

    def _on_editor_font_size_changed(self, point_size: int) -> None:
        for i in range(self._tabs.count()):
            widget = self._tabs.widget(i)
            if isinstance(widget, SmartTextEdit):
                font = widget.font()
                if font.pointSize() != point_size:
                    font.setPointSize(point_size)
                    widget.setFont(font)
        self.editor_font_size_changed.emit(point_size)

    def _tab_id_from_index(self, index: int) -> str:
        """Получает идентификатор вкладки по индексу."""
        if index < 0 or index >= self._tabs.count():
            return ""
        widget = self._tabs.widget(index)
        return self.tab_id_from_widget(widget)

    def _is_editor_tab_index(self, index: int) -> bool:
        """Проверяет, является ли вкладка с данным индексом редакторской."""
        return self._tab_id_from_index(index) == self._store.EDITOR_TAB_ID

    def _refresh_close_buttons(self) -> None:
        """Скрывает кнопку закрытия у редакторской вкладки."""
        bar = self._tabs.tabBar()
        for i in range(self._tabs.count()):
            if self._is_editor_tab_index(i):
                bar.setTabButton(i, QTabBar.ButtonPosition.RightSide, None)
                bar.setTabButton(i, QTabBar.ButtonPosition.LeftSide, None)

    # ----------------------------------------------------------------------
    # Обработчики событий QTabWidget
    # ----------------------------------------------------------------------

    def _on_current_changed(self, index: int) -> None:
        """Вызывается при смене активной вкладки."""
        if index < 0:
            return
        tab_id = self._tab_id_from_index(index)
        if tab_id:
            self._store.set_current_tab(tab_id)
            self.active_tab_changed.emit(tab_id)

    def _on_close_requested(self, index: int) -> None:
        """Вызывается при нажатии на кнопку закрытия вкладки."""
        self.close_tab(index)

    def _on_double_click(self, index: int) -> None:
        """Вызывается при двойном клике по заголовку вкладки (для переименования)."""
        if self._is_editor_tab_index(index):
            return
        # Переименование будет реализовано во внешнем классе с использованием диалога
        # Здесь только сигнализируем о необходимости
        self.tabs_changed.emit()  # Можно добавить специальный сигнал, но пока так