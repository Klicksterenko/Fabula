"""Управление вкладками редактора и синхронизация с хранилищем.

:class:`TabManager` — посредник между
:class:`~PySide6.QtWidgets.QTabWidget` (визуальная часть) и
:class:`~rpformatter.core.stores.tab_drafts_store.TabDraftsStore`
(данные). Он не рисует и не хранит: реагирует на события QTabWidget
и перекладывает их в стор, а изменения из стора отражает в QTabWidget.

Архитектурно это сервис фичи editor: использует Qt, но не является
виджетом. Управляет временем жизни редакторов (
:class:`~rpformatter.features.editor.ui.widgets.smart_text_edit.editor.SmartTextEdit`),
подсветчиков (:class:`~rpformatter.features.editor.ui.widgets.smart_text_edit.highlighter.RPSyntaxHighlighter`),
применяет настройки шрифта и звука ко всем открытым вкладкам.

Особая вкладка — **Editor** (``EDITOR_TAB_ID``): всегда открыта,
её нельзя закрыть или удалить, у неё всегда скрыта кнопка закрытия.
Все остальные — заметки, с которыми пользователь работает свободно.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal, QObject
from PySide6.QtWidgets import (
    QTabBar,
    QTabWidget,
    QTextEdit,
)

from rpformatter.app.theme import EDITOR_QSS, ui_font
from rpformatter.core.stores.app_preferences_store import AppPreferences
from rpformatter.core.stores.tab_drafts_store import TabDraftsStore
from rpformatter.features.editor.ui.widgets.smart_text_edit import SmartTextEdit
from rpformatter.features.editor.ui.widgets.smart_text_edit.highlighter import RPSyntaxHighlighter


class TabManager(QObject):
    """Управляет вкладками редактора, хранилищем черновиков и синхронизацией между ними.

    Все публичные методы работают с индексами QTabWidget (для
    операций над видимыми вкладками) или с идентификаторами вкладок
    из стора (для операций над данными). Соответствие хранится в
    виджете редактора через атрибут ``_tab_id`` — его проставляет
    :meth:`_create_editor_widget`.

    Подписка на сигналы :class:`QTabWidget` делается в конструкторе:
    смена активной вкладки, запрос на закрытие, двойной клик по
    заголовку. Все остальные действия — это явные вызовы методов
    извне.
    """

    # Сигналы для оповещения внешнего виджета об изменениях
    tabs_changed = Signal()
    """Что-то поменялось: вкладка создана, закрыта, удалена или
    переименована. Внешний виджет использует сигнал для обновления
    состояния связанных элементов (например, кнопки «Сохранить»)."""

    active_tab_changed = Signal(str)  # tab_id
    """Активная вкладка сменилась. Аргумент — идентификатор."""

    tab_renamed = Signal(str, str)  # tab_id, new_title
    """Вкладка переименована. Аргументы — идентификатор и новое имя."""

    text_updated = Signal(str, str)  # tab_id, new_text
    """Текст во вкладке изменился. Аргументы — идентификатор и
    новый текст. Эмитится на каждое изменение, поэтому подписчики
    должны быть дешёвыми."""

    editor_created = Signal(object)  # SmartTextEdit
    """Создан новый виджет редактора. Внешний код может подписаться
    и настроить дополнительно (например, зарегистрировать хоткеи)."""

    editor_font_size_changed = Signal(int)
    """Размер шрифта редактора изменился (обычно по :kbd:`Ctrl+Wheel`).
    Аргумент — новый размер в пунктах."""

    def __init__(
            self,
            tab_widget: QTabWidget,
            store: TabDraftsStore,
            parent: Optional[QObject] = None,
    ):
        """Создаёт менеджер и подписывается на сигналы QTabWidget.

        Args:
            tab_widget: Виджет вкладок. Менеджер работает с ним
                как с UI: добавляет и удаляет вкладки, читает
                текущую.
            store: Хранилище вкладок. Источник истины для данных.
            parent: Qt-родитель.
        """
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
        """Загружает сохранённые вкладки из хранилища и отображает их.

        Вызывается один раз при старте. Порядок шагов:

        1. Очистить существующие вкладки (на случай перезагрузки).
        2. Убедиться, что в сторе есть вкладка редактора.
        3. Создать виджеты для всех открытых вкладок.
        4. Скрыть кнопку закрытия у редакторской вкладки.
        5. Восстановить активную вкладку.

        Если открытых вкладок нет (первый запуск или всё закрыто
        вручную), создаётся новая вкладка-заметка.
        """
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
        """Создаёт новую вкладку-заметку.

        Вкладка добавляется и в стор, и в QTabWidget, становится
        активной, получает фокус. Эмитится :attr:`tabs_changed`.

        Returns:
            Идентификатор новой вкладки или пустая строка при ошибке.
        """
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
        """Закрывает вкладку по индексу (кроме редакторской).

        Данные вкладки остаются в сторе с флагом ``is_closed``:
        вкладку можно открыть обратно. Если попытаться закрыть
        редакторскую, ничего не произойдёт.

        Returns:
            ``True``, если вкладка была закрыта.
        """
        if self._is_editor_tab_index(index):
            return False
        tab_id = self._tab_id_from_index(index)
        if tab_id:
            self._store.close_tab(tab_id)
        self._tabs.removeTab(index)
        self.tabs_changed.emit()
        return True

    def rename_tab(self, index: int, new_title: str) -> bool:
        """Переименовывает вкладку по индексу.

        Редакторскую вкладку переименовать нельзя — её имя закреплено
        в :data:`TabDraftsStore.EDITOR_TITLE`.

        Returns:
            ``True``, если вкладка была переименована.
        """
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
        """Открывает существующую вкладку по её идентификатору.

        Если вкладка уже открыта — просто активирует. Иначе открывает
        в сторе и создаёт новый виджет.

        Returns:
            ``True``, если вкладка открыта (или уже была открыта).
        """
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
        """Удаляет вкладку из хранилища навсегда.

        В отличие от :meth:`close_tab`, стирает данные. Виджет
        вкладки удаляется из QTabWidget, если она была открыта.
        Редакторскую вкладку удалить нельзя — стор откажет.

        Returns:
            ``True``, если удаление прошло.
        """
        if not self._store.delete_tab_permanently(tab_id):
            return False
        # Удаляем виджет вкладки из QTabWidget
        for i in range(self._tabs.count() - 1, -1, -1):
            if self._tab_id_from_index(i) == tab_id:
                self._tabs.removeTab(i)
        self.tabs_changed.emit()
        return True

    def reload_from_store(self, new_store: Optional[TabDraftsStore] = None) -> None:
        """Заменяет хранилище и полностью перезагружает все вкладки.

        Используется при смене сеттинга: у каждого свой стор вкладок.
        Если передан новый стор, старый заменяется; иначе просто
        перезагружаются вкладки из текущего.

        Args:
            new_store: Новое хранилище вкладок или ``None``, чтобы
                перезагрузить текущее.
        """
        if new_store is not None:
            self._store = new_store
        # Сохраняем текущий активный редактор, но после перезагрузки он изменится
        self.load_initial_tabs()

    def active_editor(self) -> Optional[SmartTextEdit]:
        """Возвращает текущий активный редактор.

        Возвращает ``None``, если активная вкладка — не
        :class:`SmartTextEdit` (такое возможно, если вкладку
        заменили на что-то другое при кастомизации).
        """
        widget = self._tabs.currentWidget()
        return widget if isinstance(widget, SmartTextEdit) else None

    def tab_id_from_widget(self, widget: QTextEdit | None) -> str:
        """Извлекает идентификатор вкладки из виджета редактора.

        Идентификатор хранится как атрибут ``_tab_id``, установленный
        в :meth:`_create_editor_widget`. Если атрибута нет (например,
        виджет — не наш редактор), возвращается пустая строка.
        """
        if widget is None:
            return ""
        return str(getattr(widget, "_tab_id", ""))

    def is_editor_tab(self, index: int = -1) -> bool:
        """Проверяет, является ли вкладка по индексу редакторской (неудаляемой).

        Args:
            index: Индекс вкладки. ``-1`` — текущая активная.

        Returns:
            ``True``, если это неудаляемая вкладка редактора.
        """
        idx = index if index >= 0 else self._tabs.currentIndex()
        return self._tab_id_from_index(idx) == self._store.EDITOR_TAB_ID

    def update_tab_text(self, tab_id: str, new_text: str) -> None:
        """Сохраняет текст вкладки в хранилище.

        Вызывается автоматически на каждое изменение текста в
        редакторе через лямбду, подключённую в
        :meth:`_create_editor_widget`.

        Args:
            tab_id: Идентификатор вкладки.
            new_text: Полный текст вкладки.
        """
        self._store.update_text(tab_id, new_text)
        self.text_updated.emit(tab_id, new_text)

    # ----------------------------------------------------------------------
    # Приватные методы
    # ----------------------------------------------------------------------

    def apply_preferences(self, prefs: AppPreferences) -> None:
        """Применяет настройки звука и шрифта ко всем вкладкам редактора.

        Вызывается после изменения настроек приложения. Обновляет
        только редакторы, не трогая другие виджеты.

        Args:
            prefs: Снимок настроек.
        """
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
        """Находит путь к звуковому файлу.

        Пробует два варианта: путь как есть и относительно текущего
        рабочего каталога. Так работает и при запуске из исходников
        (когда путь относительный), и в собранном приложении (когда
        путь абсолютный).

        Если ни один вариант не найден, возвращает исходный путь —
        :class:`~rpformatter.features.editor.ui.widgets.smart_text_edit.typing_sound.TypingSoundManager`
        сам обработает отсутствие файла.
        """
        from pathlib import Path

        if path and Path(path).is_file():
            return path
        for candidate in (Path(path), Path.cwd() / path):
            if candidate.is_file():
                return str(candidate)
        return path

    def _create_editor_widget(self, tab_id: str, initial_text: str = "") -> SmartTextEdit:
        """Создаёт и настраивает новый виджет редактора.

        Устанавливает шрифт, звук, подключает сигналы, регистрирует
        подсветчик и, если есть начальный текст, загружает его.
        Идентификатор вкладки сохраняется в атрибуте ``_tab_id``.

        При загрузке начального текста сигналы блокируются, чтобы
        не эмитить :attr:`text_updated` до того, как виджет полностью
        готов. Но :meth:`SmartTextEdit._on_typing_pause` вызывается
        вручную — чтобы запустить проверку грамматики загруженного
        текста.

        Args:
            tab_id: Идентификатор вкладки.
            initial_text: Начальный текст для загрузки.

        Returns:
            Настроенный редактор.
        """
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
        """Применяет новый размер шрифта ко всем вкладкам редактора.

        Изменение шрифта в одной вкладке через :kbd:`Ctrl+Wheel`
        распространяется на все остальные — так пользователь видит
        одинаковый размер текста везде.

        Args:
            point_size: Новый размер в пунктах.
        """
        for i in range(self._tabs.count()):
            widget = self._tabs.widget(i)
            if isinstance(widget, SmartTextEdit):
                font = widget.font()
                if font.pointSize() != point_size:
                    font.setPointSize(point_size)
                    widget.setFont(font)
        self.editor_font_size_changed.emit(point_size)

    def _tab_id_from_index(self, index: int) -> str:
        """Получает идентификатор вкладки по индексу.

        Возвращает пустую строку для невалидных индексов — так
        вызывающий код может не проверять границы.
        """
        if index < 0 or index >= self._tabs.count():
            return ""
        widget = self._tabs.widget(index)
        return self.tab_id_from_widget(widget)

    def _is_editor_tab_index(self, index: int) -> bool:
        """Проверяет, является ли вкладка с данным индексом редакторской."""
        return self._tab_id_from_index(index) == self._store.EDITOR_TAB_ID

    def _refresh_close_buttons(self) -> None:
        """Скрывает кнопку закрытия у редакторской вкладки.

        Вызывается после добавления или удаления вкладок. Кнопки
        скрываются с обеих сторон (левой и правой), потому что
        QTabWidget позволяет настроить положение кнопки.
        """
        bar = self._tabs.tabBar()
        for i in range(self._tabs.count()):
            if self._is_editor_tab_index(i):
                bar.setTabButton(i, QTabBar.ButtonPosition.RightSide, None)
                bar.setTabButton(i, QTabBar.ButtonPosition.LeftSide, None)

    # ----------------------------------------------------------------------
    # Обработчики событий QTabWidget
    # ----------------------------------------------------------------------

    def _on_current_changed(self, index: int) -> None:
        """Вызывается при смене активной вкладки.

        Сохраняет выбор в сторе и эмитит :attr:`active_tab_changed`.
        Индекс ``-1`` (все вкладки закрыты) игнорируется.

        Args:
            index: Новый индекс активной вкладки.
        """
        if index < 0:
            return
        tab_id = self._tab_id_from_index(index)
        if tab_id:
            self._store.set_current_tab(tab_id)
            self.active_tab_changed.emit(tab_id)

    def _on_close_requested(self, index: int) -> None:
        """Вызывается при нажатии на кнопку закрытия вкладки.

        Просто перенаправляет в :meth:`close_tab`. Оставлен отдельным
        методом — чтобы при необходимости можно было добавить
        подтверждение для непустых вкладок.
        """
        self.close_tab(index)

    def _on_double_click(self, index: int) -> None:
        """Вызывается при двойном клике по заголовку вкладки.

        Редакторскую вкладку переименовывать нельзя — выходим сразу.
        Для остальных эмитится :attr:`tabs_changed`: реальное
        переименование делает внешний код через диалог
        :class:`~PySide6.QtWidgets.QInputDialog`, а менеджер
        не хранит состояние диалога.

        Args:
            index: Индекс вкладки под двойным кликом.
        """
        if self._is_editor_tab_index(index):
            return
        # Переименование будет реализовано во внешнем классе с использованием диалога
        # Здесь только сигнализируем о необходимости
        self.tabs_changed.emit()  # Можно добавить специальный сигнал, но пока так
