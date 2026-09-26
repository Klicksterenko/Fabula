"""Панель текущего наряда: правая колонка редактора персонажа.

Показывает список предметов, которые персонаж носит прямо сейчас.
По умолчанию сортируется по категориям — так наряд читается сверху
вниз, от головы к обуви. Как и
:class:`~rpformatter.features.characters.ui.dialogs.character_editor.panels.wardrobe_panel.WardrobePanel`,
панель хранит мапинг визуальных строк на индексы во внутреннем
списке, потому что сортировка меняет порядок отображения.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rpformatter.features.characters.domain.outfit import sort_outfit_by_category


class OutfitPanel(QWidget):
    """Панель текущего наряда персонажа.

    Обёртка вокруг :class:`OutfitContentWidget`. Внешний код работает
    через методы ``set_outfit`` и ``connect_signals`` — знать о
    внутренней структуре не нужно.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        title = QLabel("Текущий наряд")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.group_box = OutfitContentWidget()

        layout.addWidget(self.group_box, stretch=1)

    def connect_signals(self, add_slot, remove_slot, clear_slot) -> None:
        """Подключает три слота к кнопкам добавления, удаления и очистки."""
        self.group_box.connect_signals(add_slot, remove_slot, clear_slot)

    def set_outfit(self, outfit: list[dict]) -> None:
        """Обновляет список наряда. Делегирует в :class:`OutfitContentWidget`."""
        self.group_box.set_outfit(outfit)


class OutfitContentWidget(QWidget):
    """Внутренний виджет панели наряда: список и кнопки.

    Сортирует предметы по категориям, но хранит мапинг — визуальная
    строка → индекс в исходном списке, потому что
    :class:`~rpformatter.features.characters.ui.dialogs.character_editor.model.CharacterEditorModel`
    работает с нарядом в порядке добавления, а не в порядке сортировки.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self._visible_rows: list[int] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.meta_label = QLabel("0 предметов")
        self.meta_label.setObjectName("SectionHint")
        layout.addWidget(self.meta_label)

        self.outfit_list = QListWidget()
        layout.addWidget(self.outfit_list, stretch=1)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        self.btn_add = QPushButton("Добавить из гардероба")
        self.btn_remove = QPushButton("Удалить из наряда")
        self.btn_clear = QPushButton("Очистить наряд")

        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.btn_remove)
        btn_layout.addWidget(self.btn_clear)
        layout.addLayout(btn_layout)

    def set_outfit(self, outfit: list[dict]) -> None:
        """Заполняет список с сортировкой по категориям.

        Мапинг строится по ``id(item)`` — это надёжнее индекса, потому
        что после сортировки позиции меняются. Исходный список не
        мутируется: :func:`~rpformatter.features.characters.domain.outfit.sort_outfit_by_category`
        возвращает новый.

        Args:
            outfit: Список предметов наряда.
        """
        self.outfit_list.clear()
        self._visible_rows.clear()

        order = {id(it): i for i, it in enumerate(outfit)}
        for item in sort_outfit_by_category(outfit):
            cat = item.get("category", "Другое")
            name = item.get("name", "—")
            self.outfit_list.addItem(f"[{cat}] {name}")
            self._visible_rows.append(order[id(item)])
        self.meta_label.setText(f"{len(outfit)} предметов")

    def connect_signals(self, add_slot, remove_slot, clear_slot) -> None:
        """Подключает три слота к кнопкам.

        Кнопки: «Добавить из гардероба», «Удалить из наряда»,
        «Очистить наряд».
        """
        self.btn_add.clicked.connect(add_slot)
        self.btn_remove.clicked.connect(remove_slot)
        self.btn_clear.clicked.connect(clear_slot)

    def current_row(self) -> int:
        """Индекс выделенного предмета в исходном списке наряда.

        Returns:
            Индекс в исходном порядке или ``-1``, если ничего не выбрано.
        """
        visual_row = self.outfit_list.currentRow()
        if visual_row < 0 or visual_row >= len(self._visible_rows):
            return -1
        return self._visible_rows[visual_row]
