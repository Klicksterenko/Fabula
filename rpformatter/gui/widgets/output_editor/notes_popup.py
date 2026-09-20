# notes_popup.py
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

from rpformatter.core.models.tab_drafts_store import TabDraft, TabDraftsStore
from rpformatter.gui.theme import NOTES_POPUP_QSS


class NotesPopup(QWidget):
    """Всплывающее окно со списком заметок, поиском, нумерацией и изменяемым размером."""

    open_requested = Signal(str)  # tab_id
    delete_requested = Signal(str)  # tab_id

    def __init__(
            self,
            tabs_store: TabDraftsStore,
            parent: Optional[QWidget] = None
    ):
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
        if not q:
            return True
        text = (tab.text or "").lower()
        return q in tab.title.lower() or q in text

    def _russian_aware_sort_key(self, tab: TabDraft) -> str:
        """Ключ сортировки с корректной поддержкой русского и английского алфавита."""
        title = (tab.title or "").strip()
        return QLocale(QLocale.Language.Russian).toLower(title)

    def refresh(self) -> None:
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
        if self.parentWidget() and self.parentWidget().windowHandle():
            screen = self.parentWidget().windowHandle().screen()
            if screen:
                return screen.availableGeometry()
        screen = QApplication.primaryScreen()
        return screen.availableGeometry() if screen else None

    def _current_tab_id(self) -> str:
        item = self.list_widget.currentItem()
        if item is None:
            return ""
        return str(item.data(Qt.ItemDataRole.UserRole) or "")

    def _open_current(self) -> None:
        tab_id = self._current_tab_id()
        if tab_id:
            self.open_requested.emit(tab_id)
            self.hide()

    def _delete_current(self) -> None:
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
        """Обновляет хранилище заметок и освежает список."""
        self.tabs_store = new_store
        self.refresh()

    def show_centered(self) -> None:
        """Показать попап по центру родительского окна."""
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
        self.update()
        self.repaint()
        self._container.update()
        self._container.repaint()
        self.list_widget.viewport().update()
        self.list_widget.viewport().repaint()

    def eventFilter(self, watched, event):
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
