"""Ядро редактора: вкладки, тулбар, поиск, попапы, сборка текста.

:class:`OutputEditor` — композиционный виджет, который собирает в
одно целое всё, что относится к работе с RP-текстом:

- **Вкладки** (:class:`~rpformatter.features.editor.ui.tabs.tab_manager.TabManager`).
- **Тулбар** (:class:`~rpformatter.features.editor.ui.widgets.toolbar.EditorToolbar`).
- **Поиск и замена** (:class:`~rpformatter.features.editor.ui.widgets.find_replace_bar.FindReplaceBar`).
- **Попапы** — заметки, шаблоны, переводчик.
- **Автоформатирование** — нормализация отступов после набора.
- **Сборка и отправка** — типографика, warning, история, буфер обмена.

Виджет не хранит текст — им владеет
:class:`~rpformatter.core.stores.tab_drafts_store.TabDraftsStore`.
Правки сразу пишутся в стор через сигнал ``text_updated`` от
:class:`TabManager`. `OutputEditor` только координирует действия между
подкомпонентами и внешним миром.

Внешнее API сводится к семи методам: контекст, смена стора, смена
промпта, вставки, сборка, история, вкладки.
"""

from __future__ import annotations

from typing import Optional

import qtawesome as qta
from PySide6.QtCore import QTimer, Signal, Qt, QSize, QObject, QEvent
from PySide6.QtGui import QTextCursor, QKeyEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QTabWidget,
    QVBoxLayout,
    QWidget, QToolButton, QHBoxLayout, QMessageBox,
)

from rpformatter.app.theme import EDITOR_QSS
from rpformatter.core.stores.app_preferences_store import AppPreferences
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.tab_drafts_store import TabDraftsStore
from rpformatter.core.stores.templates_store import TemplatesStore
from rpformatter.features.editor.domain import formatting
from rpformatter.features.editor.ui.actions import (
    insert_action,
    insert_advanced_speech,
    insert_ooc,
    insert_quote,
    insert_speech,
)
from rpformatter.features.editor.ui.popups.notes_popup import NotesPopup
from rpformatter.features.editor.ui.popups.translator_popup import TranslatorPopup
from rpformatter.features.editor.ui.tabs.tab_manager import TabManager
from rpformatter.features.editor.ui.widgets.find_replace_bar import FindReplaceBar
from rpformatter.features.editor.ui.widgets.toolbar import EditorToolbar
from rpformatter.features.history import add_to_history, show_history_dialog
from rpformatter.features.templates.ui.templates_popup import TemplatesPopup
from rpformatter.shared import shortcuts


class OutputEditor(QWidget):
    """Виджет редактора RP-текста с поддержкой вкладок и инструментов.

    Собирает подкомпоненты и связывает их сигналы. Управление вкладками
    делегирует :class:`~rpformatter.features.editor.ui.tabs.tab_manager.TabManager`,
    попапы создаёт лениво при первом открытии, автоформат запускает по
    таймеру.

    Каждое действие, меняющее содержимое (вставка шаблона, сборка,
    замена), идёт через домен и :mod:`rpformatter.features.editor.ui.actions`
    — виджет сам текст не собирает и не форматирует.
    """

    # Сигналы для внешнего взаимодействия
    tabs_changed = Signal()
    """Состав вкладок изменился — созданы, закрыты, переименованы."""

    active_tab_changed = Signal(str)  # tab_id
    """Активная вкладка сменилась. Аргумент — идентификатор."""

    tab_renamed = Signal(str, str)  # tab_id, new_title
    """Вкладка переименована. Аргументы — идентификатор и новое имя."""

    send_to_deepseek_requested = Signal(str)  # final_text
    """Пользователь нажал «Собрать и отправить».

    Аргумент — финальный текст, готовый к отправке. Обработчик
    в главном окне передаст его в
    :class:`~rpformatter.features.deepseek.ui.webview.DeepSeekWebContainer`.
    """

    notes_requested = Signal()
    """Пользователь хочет открыть попап заметок."""

    editor_font_size_changed = Signal(int)
    """Размер шрифта редактора изменился через :kbd:`Ctrl+Wheel`.

    Аргумент — новый размер в пунктах. Пробрасывается наружу, чтобы
    главное окно сохранило его в настройках.
    """

    def __init__(
            self,
            parent: Optional[QWidget] = None,
            history_store=None,
            tabs_store: Optional[TabDraftsStore] = None,
            characters_store: Optional[CharactersStore] = None,
            shortcut_center: shortcuts.ShortcutCenter | None = None,
    ):
        """Собирает редактор из подкомпонентов.

        Args:
            parent: Родительский виджет.
            history_store: Стор истории сборок. Может быть ``None`` —
                тогда история не сохраняется, но редактор работает.
            tabs_store: Стор вкладок. Если ``None``, создаётся новый
                со стандартными настройками. В обычной работе
                передаётся из главного окна.
            characters_store: Стор персонажей. Нужен попапу шаблонов
                для подстановки имён. Если ``None``, шаблоны не
                откроются.
            shortcut_center: Общий центр горячих клавиш. Если ``None``,
                создаётся локальный — приложение будет работать, но
                без координации с другими фичами.
        """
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
        """Применяет настройки редактора: звук, шрифт, чекбоксы, автоформат.

        Вызывается главным окном при старте и после сохранения настроек.

        Args:
            prefs: Снимок настроек. Внутри нормализуется через
                :meth:`AppPreferences.clamp`.
            update_toolbar_defaults: Если ``True``, синхронизирует
                значения чекбоксов тулбара со значениями по умолчанию
                из настроек. Обычно ``True`` после сохранения настроек
                и ``False`` при переключении сеттинга.
        """
        self._app_prefs = prefs.clamp()
        self.tab_manager.apply_preferences(self._app_prefs)
        if update_toolbar_defaults:
            if self.warning_checkbox:
                self.warning_checkbox.setChecked(self._app_prefs.default_warning_checked)

    def _setup_ui(self) -> None:
        """Собирает весь UI редактора и подписывается на сигналы.

        Порядок важен: сначала создаются вкладки и менеджер, потом
        попапы и тулбар, потом регистрируются горячие клавиши. Попапы
        создаются один раз и переиспользуются — чтобы не тратить
        время на их построение при каждом открытии.
        """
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
        """Регистрирует горячие клавиши внутри виджета редактора.

        Некоторые комбинации (например, :kbd:`Ctrl+F`) перехватываются
        самим :class:`~PySide6.QtWidgets.QTextEdit` и не доходят до
        :class:`~PySide6.QtGui.QShortcut`. Для них нужен отдельный
        мост-перехватчик событий — он подключается методом
        :meth:`~rpformatter.shared.shortcuts.shortcuts.ShortcutCenter.register_text_edit_bridge`.

        Args:
            editor: Виджет редактора. Если это не
                :class:`~rpformatter.features.editor.ui.widgets.smart_text_edit.SmartTextEdit`,
                регистрация пропускается.
        """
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
        """Открывает или активирует панель поиска.

        Если панель уже открыта — просто переносит фокус в поле поиска
        и выделяет текст. Если закрыта — открывает на активном
        редакторе.
        """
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
        """Переключает панель поиска на новый активный редактор.

        Вызывается при смене вкладки: если панель открыта, она должна
        искать в новом редакторе.
        """
        if not self._find_bar.is_active():
            return
        editor = self.tab_manager.active_editor()
        self._find_bar.set_editor(editor)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Перехватывает :kbd:`Ctrl+Tab` и :kbd:`Ctrl+Shift+Tab`.

        QTabWidget не поддерживает переключение вкладок этими
        комбинациями из коробки — перехватываем вручную.

        Args:
            watched: Виджет, поймавший событие.
            event: Событие Qt.

        Returns:
            ``True``, если событие обработано.
        """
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
        """Создаёт контейнер с кнопками в углу таб-бара.

        Две кнопки: «новая заметка» и «поиск заметок». Размещаются
        в правом верхнем углу вкладок через
        :meth:`QTabWidget.setCornerWidget`.

        Returns:
            Готовый виджет-контейнер.
        """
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
        """Связывает сигналы менеджера вкладок с обработчиками.

        Часть сигналов транслируется наружу без изменений (например,
        ``active_tab_changed``). Часть обрабатывается внутри — обновление
        тулбара при смене вкладки, синхронизация панели поиска,
        отслеживание изменений текста для автоформата.
        """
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
        """Устанавливает контекст для шаблонов вставки.

        Контекст — это имя активного персонажа и warning-промпт
        текущего сеттинга. Первое используется шаблонами реплик и
        действий, второе — при сборке текста.

        Args:
            current_character: Полное имя активного персонажа.
                Пустая строка допустима — домен подставит заглушку.
            warning_prompt: Текст warning-блока для текущего сеттинга.
        """
        self.current_character = current_character or ""
        self.warning_prompt = warning_prompt

    def set_tabs_store(self, new_store: TabDraftsStore) -> None:
        """Заменяет хранилище заметок и обновляет все связанные компоненты.

        Вызывается главным окном при смене сеттинга: у каждого
        сеттинга свой стор вкладок. Менеджер вкладок перезагружает
        их из нового стора, попап заметок тоже переключается.

        Args:
            new_store: Новое хранилище вкладок.
        """
        self.tabs_store = new_store
        self.tab_manager.reload_from_store(new_store)
        self._notes_popup.set_tabs_store(new_store)

    def set_prompt_key(self, prompt_key: str) -> None:
        """Устанавливает ключ текущего промпта (для доступа к персонажам).

        Нужен попапу шаблонов, чтобы получить список персонажей для
        подстановки в плейсхолдеры. Если попап уже создан — ключ
        прокидывается в него.

        Args:
            prompt_key: Название активного сеттинга.
        """
        self._current_prompt_key = prompt_key
        if self._templates_popup:
            self._templates_popup.set_prompt_key(prompt_key)

    def show_translator_popup(self) -> None:
        """Открывает панель переводчика.

        При повторном вызове переиспользует существующий попап —
        создаёт его только при первом открытии. Активный редактор
        передаётся в попап для подстановки выделенного текста.
        """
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
        """Открывает попап с шаблонами.

        Требует доступного стора персонажей — без него попап не
        сможет подставлять имена. Если стора нет, показывает
        предупреждение.

        При повторном вызове переиспользует существующий попап.
        Промпт-ключ устанавливается один раз при создании.
        """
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
        """Вставляет шаблон действия ``* Имя  *`` в активный редактор."""
        editor = self.tab_manager.active_editor()
        if editor:
            insert_action(editor, self.current_character)

    def insert_speech(self) -> None:
        """Вставляет шаблон реплики ``Имя: `` в активный редактор."""
        editor = self.tab_manager.active_editor()
        if editor:
            insert_speech(editor, self.current_character)

    def insert_advanced_speech(self) -> None:
        """Вставляет шаблон расширенной реплики ``Имя (): `` в активный редактор."""
        editor = self.tab_manager.active_editor()
        if editor:
            insert_advanced_speech(editor, self.current_character)

    def insert_ooc(self) -> None:
        """Вставляет шаблон заметки вне персонажа ``[ OOC:  ]``."""
        editor = self.tab_manager.active_editor()
        if editor:
            insert_ooc(editor)

    def insert_quote(self) -> None:
        """Открывает диалог ввода и вставляет цитату в активный редактор."""
        editor = self.tab_manager.active_editor()
        if editor:
            insert_quote(editor)

    # ----------------------------------------------------------------------
    # Сборка и отправка
    # ----------------------------------------------------------------------

    def build_and_send(self) -> None:
        """Собирает текст, копирует в буфер и отправляет в DeepSeek.

        Последовательность: :meth:`build_final` (типографика +
        warning + история + копирование в буфер) → эмит
        :attr:`send_to_deepseek_requested` → очистка редактора.

        Текст берётся **после** сборки — типографика изменила
        содержимое, и в DeepSeek должно уйти именно оно.

        Редактор очищается только при успешной отправке — если
        :meth:`build_final` ничего не сделал (пустой текст или не
        вкладка редактора), очистки не будет.
        """
        if not self.build_final():
            return

        editor = self.tab_manager.active_editor()
        if editor is None:
            return
        text = editor.toPlainText().strip()
        if not text:
            return

        self.send_to_deepseek_requested.emit(text)
        editor.clear()

    def build_final(self) -> bool:
        """Применяет типографику, добавляет warning, копирует в буфер.

        Работает только для вкладки «Редактор» — заметки не собираются.
        Последовательность:

        1. Взять текст из редактора, обрезать пробелы в конце.
        2. Применить типографику и, если включено, дописать warning.
        3. Добавить результат в историю сборок.
        4. Заменить текст в редакторе на финальный.
        5. Выделить весь текст и скопировать в буфер.

        Шаг 4 нужен, чтобы пользователь видел именно тот текст,
        который уйдёт в DeepSeek: типографика могла изменить
        тире, кавычки и отступы.
        """
        editor = self.tab_manager.active_editor()
        if editor is None:
            return False
        # Работает только для вкладки "Редактор"
        if not self.tab_manager.is_editor_tab():
            return False

        raw = editor.toPlainText().rstrip()
        if not raw:
            return False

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
        return True

    # ----------------------------------------------------------------------
    # История
    # ----------------------------------------------------------------------

    def show_history(self) -> None:
        """Открывает диалог истории сборок.

        Диалог позволяет выбрать одну из последних сборок и вставить
        её текст в активный редактор. Если истории нет — покажет
        информационное сообщение.
        """
        editor = self.tab_manager.active_editor()
        if editor:
            show_history_dialog(self, self.history_store, editor)

    # ----------------------------------------------------------------------
    # Управление вкладками (делегируется TabManager)
    # ----------------------------------------------------------------------

    def new_tab(self) -> None:
        """Создаёт новую вкладку-заметку."""
        self.tab_manager.create_new_tab()

    def close_current_tab(self) -> None:
        """Закрывает активную вкладку, если она закрываемая."""
        idx = self.tabs.currentIndex()
        if idx >= 0:
            self.tab_manager.close_tab(idx)

    def next_tab(self) -> None:
        """Переключает на следующую вкладку по кругу."""
        count = self.tabs.count()
        if count > 1:
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + 1) % count)

    def prev_tab(self) -> None:
        """Переключает на предыдущую вкладку по кругу."""
        count = self.tabs.count()
        if count > 1:
            self.tabs.setCurrentIndex((self.tabs.currentIndex() - 1 + count) % count)

    def open_tab(self, tab_id: str) -> bool:
        """Открывает вкладку по идентификатору.

        Returns:
            ``True``, если вкладка открыта или уже была открыта.
        """
        return self.tab_manager.open_tab(tab_id)

    def delete_note(self, tab_id: str) -> bool:
        """Удаляет заметку безвозвратно.

        Returns:
            ``True``, если удаление прошло.
        """
        return self.tab_manager.delete_tab_permanently(tab_id)

    def _show_notes_popup(self) -> None:
        """Показывает попап с заметками по центру родительского окна."""
        # Обновляем список перед показом
        self._notes_popup.refresh()
        self._notes_popup.show_centered()

    def _open_note_from_popup(self, tab_id: str) -> None:
        """Открывает заметку по сигналу от попапа."""
        self.open_tab(tab_id)

    def _delete_note_from_popup(self, tab_id: str) -> None:
        """Удаляет заметку и обновляет попап."""
        self.delete_note(tab_id)
        self._notes_popup.refresh()

    # ----------------------------------------------------------------------
    # Приватные методы (автоформатирование, обновление UI)
    # ----------------------------------------------------------------------

    def _on_tab_text_updated(self, tab_id: str, text: str) -> None:
        """Планирует автоформат при появлении тройных переводов строк.

        Автоформат сработает не сразу, а через
        :attr:`_autofmt_timer` — чтобы не мешать набору. Если
        пользователь набирает быстро, таймер перезапускается на
        каждое изменение, и нормализация происходит только после
        паузы.

        Форматирование работает только если включено в настройках.

        Args:
            tab_id: Идентификатор вкладки, где изменился текст.
            text: Новый текст вкладки.
        """
        if self._autofmt_in_progress or not self._app_prefs.auto_normalize_paragraphs:
            return
        if "\n\n\n" in text:
            self._pending_autofmt_tab_id = tab_id
            self._autofmt_timer.start()

    def _normalize_paragraph_gaps(self) -> None:
        """Нормализует тройные и более переносы строк в активной вкладке.

        Работает только для той вкладки, для которой был запущен
        таймер — если пользователь успел переключиться на другую,
        ничего не произойдёт. Позиция курсора сохраняется — она
        пересчитывается по новой длине префикса.

        Флаг :attr:`_autofmt_in_progress` предотвращает рекурсию:
        замена текста через :meth:`setPlainText` эмитит
        ``text_updated``, который снова запустил бы автоформат.
        """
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
        """Обновляет состояние UI при смене вкладки.

        Синхронизирует панель поиска с новым редактором и
        переключает видимость кнопок тулбара, специфичных для
        вкладки «Редактор».
        """
        self._sync_find_bar_editor()
        self._refresh_toolbar_state()

    def _refresh_toolbar_state(self) -> None:
        """Показывает/скрывает элементы тулбара в зависимости от типа вкладки.

        Кнопка «Собрать» и чекбокс «Предупреждение» видны только
        во вкладке «Редактор».
        """
        is_editor = self.tab_manager.is_editor_tab()
        self._toolbar.set_editor_mode_active(is_editor)

    def _rename_tab_at(self, index: int) -> None:
        """Открывает диалог переименования вкладки.

        Редакторскую вкладку переименовать нельзя — выходим сразу.
        Диалог использует :class:`~PySide6.QtWidgets.QInputDialog` с
        текущим именем по умолчанию. Если пользователь ввёл то же
        имя или пустую строку, ничего не меняется.

        Args:
            index: Индекс вкладки под двойным кликом.
        """
        if index < 0:
            return
        if self.tab_manager.is_editor_tab(index):
            return

        old_title = self.tabs.tabText(index)

        dialog = QInputDialog(self)
        dialog.setWindowTitle("Переименовать вкладку")
        dialog.setLabelText("Имя:")

        dialog.setInputMode(QInputDialog.TextInput)
        dialog.setTextValue(old_title)
        dialog.resize(325, 200)

        if dialog.exec() == QInputDialog.Accepted:
            new_title = dialog.textValue().strip()
            if new_title and new_title != old_title:
                self.tab_manager.rename_tab(index, new_title)

    def insert_into_active_tab(self, text: str) -> None:
        """Вставляет текст в позицию курсора активного редактора."""
        editor = self.tab_manager.active_editor()
        if editor is None:
            return
        cursor = editor.textCursor()
        cursor.insertText(text)
        editor.setTextCursor(cursor)

    def switch_to_editor_tab(self) -> None:
        """Переключает на вкладку «Редактор».

        Используется после создания промпта в
        :class:`~rpformatter.features.prompt_builder.ui.dialog.PromptBuilderDialog`,
        чтобы вставка через :meth:`insert_into_active_tab` гарантированно
        попала в редактор, а не в случайную заметку.

        Если вкладки «Редактор» нет (например, менеджер вкладок её
        ещё не создал) — метод ничего не делает: активной остаётся
        текущая вкладка, вставка пойдёт в неё.
        """
        for i in range(self.tabs.count()):
            if self.tab_manager.is_editor_tab(i):
                self.tabs.setCurrentIndex(i)
                return
