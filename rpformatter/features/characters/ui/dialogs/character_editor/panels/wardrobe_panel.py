"""Панель гардероба: список всех предметов одежды с фильтром.

Используется внутри :class:`~rpformatter.features.characters.ui.dialogs.character_editor.dialog.CharacterEditorDialog`
как левая колонка вкладки «Одежда и пресеты». Панель хранит собственный
список видимых строк — мапинг между визуальной строкой в
:class:`~PySide6.QtWidgets.QListWidget` и индексом во внутреннем списке,
который приходит из модели.

Мапинг нужен потому, что фильтр может скрывать часть предметов:
если пользователь отфильтровал список и выделил третий видимый
элемент, во внутреннем списке он может быть десятым. Метод
:meth:`WardrobePanel.current_row` возвращает именно внутренний индекс —
именно его ждёт
:class:`~rpformatter.features.characters.ui.dialogs.character_editor.model.CharacterEditorModel`.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class WardrobePanel(QWidget):
    """Панель гардероба: список предметов и кнопки CRUD.

    Панель пассивна: она не меняет данные сама, только сигналит
    диалогу через слоты, которые подключаются снаружи методами
    ``connect_*``. Такой подход позволяет держать всю логику в
    :class:`~rpformatter.features.characters.ui.dialogs.character_editor.model.CharacterEditorModel`,
    а панель оставить тонким слоем представления.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: list[dict] = []
        self._visible_rows: list[int] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        title = QLabel("Гардероб")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.meta_label = QLabel("0 предметов")
        self.meta_label.setObjectName("SectionHint")
        layout.addWidget(self.meta_label)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Фильтр по категории, названию или описанию")
        self.filter_edit.textChanged.connect(self._fill_list)
        layout.addWidget(self.filter_edit)

        self.items_list = QListWidget()
        layout.addWidget(self.items_list, stretch=1)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        self.btn_add = QPushButton("Создать")
        self.btn_edit = QPushButton("Редактировать")
        self.btn_delete = QPushButton("Удалить")

        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.btn_edit)
        btn_layout.addWidget(self.btn_delete)
        layout.addLayout(btn_layout)

    def set_items(self, items: list[dict]) -> None:
        """Устанавливает список предметов и перерисовывает его.

        Сохраняет ссылку на исходный список (без копии), чтобы
        :meth:`current_row` возвращал индексы, валидные для модели.
        Вызывается диалогом при каждом обновлении от модели.

        Args:
            items: Список предметов. Каждый — словарь с полями
                ``category``, ``name``, ``description``.
        """
        self._items = items
        self._fill_list()

    def get_items(self) -> list[dict]:
        """Возвращает ссылку на текущий список предметов.

        Не копию: диалог и модель работают с одним и тем же списком.
        """
        return self._items

    def _fill_list(self) -> None:
        """Перестраивает визуальный список с учётом активного фильтра.

        Сравнение с фильтром идёт без учёта регистра по конкатенации
        «категория + название + описание». Одновременно заполняется
        :attr:`_visible_rows` — мапинг визуальной строки на индекс
        во внутреннем списке.
        """
        self.items_list.clear()
        self._visible_rows.clear()
        query = self.filter_edit.text().strip().lower()

        for row, item in enumerate(self._items):
            cat = item.get("category", "Другое")
            name = item.get("name", "—")
            desc = item.get("description", "")

            haystack = f"{cat} {name} {desc}".lower()
            if query and query not in haystack:
                continue

            self.items_list.addItem(f"[{cat}] {name}")
            self._visible_rows.append(row)

        self.meta_label.setText(f"Показано: {len(self._visible_rows)} из {len(self._items)}")

    # Методы для внешнего подключения сигналов

    def connect_add(self, slot) -> None:
        """Подключает слот к кнопке «Создать»."""
        self.btn_add.clicked.connect(slot)

    def connect_edit(self, slot) -> None:
        """Подключает слот к кнопке «Редактировать»."""
        self.btn_edit.clicked.connect(slot)

    def connect_delete(self, slot) -> None:
        """Подключает слот к кнопке «Удалить»."""
        self.btn_delete.clicked.connect(slot)

    def current_row(self) -> int:
        """Возвращает индекс выделенного предмета во внутреннем списке.

        Не индекс визуальной строки — именно внутренний индекс,
        валидный для :class:`~rpformatter.features.characters.ui.dialogs.character_editor.model.CharacterEditorModel`
        и учитывающий активный фильтр.

        Returns:
            Индекс во внутреннем списке или ``-1``, если ничего не
            выбрано или индекс вышел за границы.
        """
        visible_row = self.items_list.currentRow()
        if visible_row < 0 or visible_row >= len(self._visible_rows):
            return -1
        return self._visible_rows[visible_row]

    def current_item_data(self) -> dict | None:
        """Возвращает данные выделенного предмета или ``None``.

        Удобная обёртка над :meth:`current_row` — сразу отдаёт
        словарь предмета вместо индекса.
        """
        row = self.current_row()
        if row >= 0 and row < len(self._items):
            return self._items[row]
        return None
