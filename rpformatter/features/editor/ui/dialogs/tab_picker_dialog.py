"""Диалог выбора закрытой вкладки.

Модальное окно со списком закрытых заметок и поиском. Используется,
когда пользователь хочет открыть ранее закрытую вкладку: список
ограничен только закрытыми, открытые в диалоге не показываются.

Список ищется через
:meth:`~rpformatter.core.stores.tab_drafts_store.TabDraftsStore.search_closed`,
который умеет фильтровать по подстроке в названии или тексте.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from rpformatter.core.stores.tab_drafts_store import TabDraft, TabDraftsStore


class TabPickerDialog(QDialog):
    """Диалог выбора закрытой вкладки из списка.

    После закрытия с кодом ``Accepted`` выбранный идентификатор
    доступен в атрибуте :attr:`TabPickerDialog.selected_tab_id`.
    Диалог не открывает вкладку сам — только сообщает, какую выбрал
    пользователь. Открытие делает вызывающий код.
    """

    def __init__(self, tabs_store: TabDraftsStore, parent=None):
        """Создаёт диалог и наполняет список закрытых вкладок.

        Список заполняется сразу, с пустым фильтром. Первый элемент
        выделяется автоматически — чтобы двойной клик или Enter
        сразу сработали, без предварительного клика по строке.

        Args:
            tabs_store: Хранилище вкладок.
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self.tabs_store = tabs_store
        self.selected_tab_id = ""

        self.setWindowTitle("Открыть вкладку")
        self.setMinimumWidth(520)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        layout.addWidget(QLabel("Поиск по названию и тексту"))

        self.search = QLineEdit()
        self.search.setPlaceholderText("Введите часть названия или текста...")
        self.search.textChanged.connect(self._refresh)
        layout.addWidget(self.search)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(lambda _: self._accept_selected())
        layout.addWidget(self.list_widget, stretch=1)

        actions = QHBoxLayout()
        actions.addStretch(1)
        open_btn = QPushButton("Открыть")
        cancel_btn = QPushButton("Отмена")
        open_btn.clicked.connect(self._accept_selected)
        cancel_btn.clicked.connect(self.reject)
        actions.addWidget(open_btn)
        actions.addWidget(cancel_btn)
        layout.addLayout(actions)

        self._refresh()
        self.search.setFocus()

    def _refresh(self) -> None:
        """Перестраивает список с учётом текущего текста поиска.

        Вызывается при каждом изменении :attr:`search` и один раз
        при инициализации. Если после фильтрации есть хоть один
        элемент, первый выделяется автоматически.
        """
        query = self.search.text()
        items = self.tabs_store.search_closed(query)
        self.list_widget.clear()
        for tab in items:
            self._add_item(tab)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _add_item(self, tab: TabDraft) -> None:
        """Добавляет одну заметку в список.

        Формат строки: ``Название - <фрагмент текста>``. Если у
        заметки нет текста, остаётся только название. Фрагмент
        обрезается до 90 символов, переводы строк заменяются на
        пробелы — так строка остаётся однострочной.

        Идентификатор вкладки сохраняется в ``UserRole`` — потом
        извлекается в :meth:`_accept_selected`.

        Args:
            tab: Данные вкладки из хранилища.
        """
        preview = (tab.text or "").replace("\n", " ").strip()
        if len(preview) > 90:
            preview = preview[:90] + "..."
        label = tab.title if not preview else f"{tab.title} - {preview}"
        item = QListWidgetItem(label)
        item.setData(Qt.ItemDataRole.UserRole, tab.tab_id)
        self.list_widget.addItem(item)

    def _accept_selected(self) -> None:
        """Фиксирует выбор и закрывает диалог с кодом ``Accepted``.

        Если ничего не выбрано или идентификатор пуст, диалог
        остаётся открытым — пользователь должен явно подтвердить
        открытие.
        """
        item = self.list_widget.currentItem()
        if item is None:
            return
        self.selected_tab_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not self.selected_tab_id:
            return
        self.accept()
