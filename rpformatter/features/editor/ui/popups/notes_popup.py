"""Всплывающее окно со списком заметок.

Открывается по кнопке-лупе в углу панели вкладок редактора или по
горячей клавише. Показывает все заметки сеттинга, позволяет искать
по названию, открыть или удалить заметку.

Окно реализовано как :class:`~PySide6.QtWidgets.QWidget` с флагами
``Popup`` и ``FramelessWindowHint``: у него нет системной рамки, оно
закрывается при клике мимо, его можно перетаскивать за заголовок.
Тень рисуется через :class:`~PySide6.QtWidgets.QGraphicsDropShadowEffect`.

На Windows сочетание ``Popup + Frameless + TranslucentBackground``
даёт артефакт «прозрачно до первого ховера». Чтобы этого избежать,
полупрозрачный фон включается только на не-Windows системах; на
Windows виджет рисуется с обычным фоном, но с тенью.

Все действия попап не выполняет сам: он только эмитит
:attr:`NotesPopup.open_requested` и :attr:`NotesPopup.delete_requested`.
Что делать с этими сигналами — решает
:class:`~rpformatter.features.editor.ui.widgets.output_editor.OutputEditor`.
"""

from __future__ import annotations

import sys
from typing import Optional

import qtawesome as qta
from PySide6.QtCore import Qt, Signal, QSize, QEvent, QLocale, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QGraphicsDropShadowEffect
)

from rpformatter.app.theme import NOTES_POPUP_QSS
from rpformatter.core.stores.tab_drafts_store import TabDraft, TabDraftsStore


class NotesPopup(QWidget):
    """Всплывающее окно со списком заметок, поиском, нумерацией и изменяемым размером.

    Названия заметок сортируются по русскому алфавиту через
    :class:`~PySide6.QtCore.QLocale` — обычный ``sorted`` дал бы
    неправильный порядок для кириллицы. Размер окна подстраивается
    под количество заметок: до 15 элементов высота растёт линейно,
    после — фиксируется.
    """

    open_requested = Signal(str)  # tab_id
    """Эмитится, когда пользователь выбрал заметку для открытия.

    Аргумент — идентификатор вкладки. Обработчик должен открыть
    вкладку в редакторе (если закрыта) и активировать её.
    """

    delete_requested = Signal(str)  # tab_id
    """Эмитится после подтверждения удаления заметки.

    Аргумент — идентификатор вкладки. Обработчик должен удалить
    вкладку безвозвратно, включая её текст.
    """

    def __init__(
            self,
            tabs_store: TabDraftsStore,
            parent: Optional[QWidget] = None
    ):
        """Создаёт попап и наполняет список заметок.

        Args:
            tabs_store: Хранилище вкладок. Попап не копирует данные,
                а каждый раз читает из стора — так список всегда
                актуален после правок в редакторе.
            parent: Родительский виджет. Обычно
                :class:`~rpformatter.features.editor.ui.widgets.output_editor.OutputEditor`.
        """
        super().__init__(parent)
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        # На Windows сочетание Popup+Frameless+Translucent может давать
        # "прозрачный до ховера" артефакт; выключаем прозрачный фон там.
        if not sys.platform.startswith("win"):
            self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.tabs_store = tabs_store
        self.setObjectName("rp_notes_popup")
        self.setMinimumWidth(500)
        self.setMinimumHeight(260)

        # Тень
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 120))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)

        # Основной контейнер
        container = QWidget(self)
        container.setObjectName("popup_container")
        container.setAttribute(Qt.WA_StyledBackground, True)
        self._container = container
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(8)

        # Заголовок
        self.title = QLabel("📝  Заметки")
        self.title.setObjectName("popup_title")
        self.title.setCursor(Qt.CursorShape.SizeAllCursor)
        self.title.installEventFilter(self)
        main_layout.addWidget(self.title)

        # Поле поиска
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Поиск заметок...")
        self.search.textChanged.connect(self.refresh)
        main_layout.addWidget(self.search)

        # Список заметок
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("rp_notes_list")
        self.list_widget.itemDoubleClicked.connect(self._open_current)
        main_layout.addWidget(self.list_widget, stretch=1)

        # Нижняя панель
        bottom_bar = QWidget()
        bottom_bar.setAttribute(Qt.WA_StyledBackground, True)
        bar_layout = QHBoxLayout(bottom_bar)
        bar_layout.setContentsMargins(0, 8, 0, 8)
        bar_layout.setSpacing(12)

        self.open_btn = QPushButton()
        self.open_btn.setIcon(qta.icon('fa5s.folder-open', color='#d4d4d4'))
        self.open_btn.setIconSize(QSize(16, 16))
        self.open_btn.setToolTip("Открыть")
        self.open_btn.clicked.connect(self._open_current)

        self.delete_btn = QPushButton()
        self.delete_btn.setIcon(qta.icon('fa5s.trash-alt', color='#d4d4d4'))
        self.delete_btn.setIconSize(QSize(16, 16))
        self.delete_btn.setToolTip("Удалить")
        self.delete_btn.clicked.connect(self._delete_current)

        bar_layout.addWidget(self.open_btn)
        bar_layout.addWidget(self.delete_btn)
        bar_layout.addStretch(1)

        main_layout.addWidget(bottom_bar)

        container_layout = QVBoxLayout(self)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.addWidget(container)

        self._drag_pos = None
        self._drag_start_geometry = None

        self.setStyleSheet(NOTES_POPUP_QSS)

        self.refresh()

    def _matches_query(self, tab: TabDraft, q: str) -> bool:
        """Проверяет, попадает ли заметка под фильтр.

        Ищет подстроку без учёта регистра в названии и тексте. Пустой
        запрос пропускает всё.

        .. note::
           Метод не используется в текущей логике
           :meth:`refresh` — тот фильтрует только по названию.
           Оставлен как альтернативная реализация, если решим
           расширить область поиска.
        """
        if not q:
            return True
        text = (tab.text or "").lower()
        return q in tab.title.lower() or q in text

    def _russian_aware_sort_key(self, tab: TabDraft) -> str:
        """Ключ сортировки с корректной поддержкой русского и английского алфавита.

        Использует :class:`~PySide6.QtCore.QLocale` с русской локалью:
        обычное сравнение строк в Python дало бы порядок по кодам
        символов, где «Я» идёт раньше «А».
        """
        title = (tab.title or "").strip()
        return QLocale(QLocale.Language.Russian).toLower(title)

    def refresh(self) -> None:
        """Перестраивает список заметок с учётом фильтра.

        Заголовок каждой строки нумеруется — так пользователь видит,
        сколько заметок в списке. Размер окна подстраивается под
        количество элементов: если заметок больше 15, высота
        перестаёт расти, а список становится прокручиваемым.
        """
        query = (self.search.text() or "").strip().lower()
        self.list_widget.clear()
        notes = self.tabs_store.list_notes()

        # Фильтр: только заголовки, содержащие query (без учёта регистра)
        if query:
            filtered = [tab for tab in notes if query in tab.title.lower()]
        else:
            filtered = notes[:]

        filtered.sort(key=self._russian_aware_sort_key)

        for idx, tab in enumerate(filtered, start=1):
            display_text = f"{idx}. {tab.title}"
            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, tab.tab_id)
            self.list_widget.addItem(item)

        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

        item_count = min(len(filtered), 15)
        target_height = 250 + item_count * 28
        self.setFixedHeight(target_height)

    def _screen_available_geometry(self):
        """Возвращает доступную область экрана родительского окна.

        Использует экран, на котором находится родитель, а не
        первичный. Это важно для multi-monitor систем: иначе
        попап мог бы оказаться за пределами рабочей области.

        Returns:
            :class:`~PySide6.QtCore.QRect` доступной области или
            ``None``, если экран не определился.
        """
        if self.parentWidget() and self.parentWidget().windowHandle():
            screen = self.parentWidget().windowHandle().screen()
            if screen:
                return screen.availableGeometry()
        screen = QApplication.primaryScreen()
        return screen.availableGeometry() if screen else None

    def _current_tab_id(self) -> str:
        """Возвращает идентификатор выделенной заметки или пустую строку."""
        item = self.list_widget.currentItem()
        if item is None:
            return ""
        return str(item.data(Qt.ItemDataRole.UserRole) or "")

    def _open_current(self) -> None:
        """Эмитит сигнал на открытие выделенной заметки.

        Попап скрывается сразу после эмита — чтобы не закрывать его
        вручную в каждом обработчике. Если ничего не выбрано, ничего
        не делается.
        """
        tab_id = self._current_tab_id()
        if tab_id:
            self.open_requested.emit(tab_id)
            self.hide()

    def _delete_current(self) -> None:
        """Запрашивает подтверждение и эмитит сигнал на удаление.

        Удаление необратимо — заметка стирается вместе с текстом.
        После подтверждения список обновляется, чтобы удалённая
        заметка исчезла из попапа сразу.
        """
        tab_id = self._current_tab_id()
        if not tab_id:
            return
        reply = QMessageBox.question(
            self,
            "Удалить заметку",
            "Удалить заметку навсегда?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.delete_requested.emit(tab_id)
            self.refresh()

    def set_tabs_store(self, new_store: TabDraftsStore) -> None:
        """Обновляет хранилище заметок и освежает список.

        Вызывается при смене сеттинга: у каждого сеттинга свой стор
        вкладок, и попап должен переключиться на новый.

        Args:
            new_store: Новое хранилище вкладок.
        """
        self.tabs_store = new_store
        self.refresh()

    def show_centered(self) -> None:
        """Показывает попап по центру родительского окна.

        Позиционирование с учётом доступной области экрана: попап
        не должен выходить за границы рабочего стола, даже если
        родительское окно большое или развёрнуто на весь экран.

        После показа трижды форсируется перерисовка (сразу и через
        0 и 16 мс). Это обход бага рендеринга на Windows, где первый
        кадр иногда рисуется прозрачным или с артефактами.
        """
        self.refresh()
        available_geo = self._screen_available_geometry()
        if available_geo is not None:
            max_height = max(260, int(available_geo.height() * 0.9))
            max_width = max(500, int(available_geo.width() * 0.9))
            self.setFixedHeight(min(self.height(), max_height))
            self.setFixedWidth(min(max_width, max(500, self.sizeHint().width())))

        if self.parent():
            parent_geo = self.parent().geometry()
            self_size = self.size()
            x = parent_geo.x() + (parent_geo.width() - self_size.width()) // 2
            y = parent_geo.y() + (parent_geo.height() - self_size.height()) // 2
            if available_geo is not None:
                x = max(available_geo.left(), min(x, available_geo.right() - self_size.width() + 1))
                y = max(available_geo.top(), min(y, available_geo.bottom() - self_size.height() + 1))
            self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        # Форсируем перерисовку в текущем и следующем цикле UI,
        # чтобы убрать плавающие артефакты первого кадра.
        self._force_repaint()
        QTimer.singleShot(0, self._force_repaint)
        QTimer.singleShot(16, self._force_repaint)
        self.search.setFocus()

    def _force_repaint(self) -> None:
        """Форсирует перерисовку виджета и всех дочерних элементов.

        Обход бага Windows: после показа фреймворк-попапа первый кадр
        иногда не отрисовывается до первого события ввода. Вызов
        ``update`` + ``repaint`` на нескольких уровнях (сам попап,
        контейнер, viewport списка) заставляет систему отрисовать всё
        немедленно.
        """
        self.update()
        self.repaint()
        self._container.update()
        self._container.repaint()
        self.list_widget.viewport().update()
        self.list_widget.viewport().repaint()

    def eventFilter(self, watched, event):
        """Обрабатывает перетаскивание попапа за заголовок.

        Перехватывает события мыши на виджете :attr:`title`:
        нажатие запоминает начальную позицию, движение перемещает
        окно, отпускание сбрасывает состояние. Курсор меняется на
        ``SizeAllCursor`` при наведении — задан в конструкторе через
        :meth:`setCursor`.

        Args:
            watched: Виджет, на котором произошло событие.
            event: Событие Qt.

        Returns:
            ``True``, если событие обработано; иначе результат
            родительской реализации.
        """
        if watched == self.title:
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._drag_pos = event.globalPosition().toPoint()
                self._drag_start_geometry = self.geometry()
                return True
            elif event.type() == QEvent.MouseMove and self._drag_pos is not None:
                delta = event.globalPosition().toPoint() - self._drag_pos
                new_pos = self._drag_start_geometry.topLeft() + delta
                self.move(new_pos)
                return True
            elif event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                self._drag_pos = None
                self._drag_start_geometry = None
                return True
        return super().eventFilter(watched, event)
