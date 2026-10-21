"""Диалог управления и выбора сеттингов.

Позволяет искать сеттинги, группировать их (Drag and Drop) и
создавать новые категории. Сохраняет структуру групп в QSettings.
"""

from __future__ import annotations

import json
from typing import Optional

import qtawesome as qta
from PySide6.QtCore import Qt, Signal, QSettings, QSize
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QPushButton,
    QInputDialog,
    QAbstractItemView,
    QMessageBox,
)

from rpformatter.app.theme import SETTINGS_POPUP_QSS, apply_panel_ui_fonts


class SettingsTreeWidget(QTreeWidget):
    """Кастомное дерево для перехвата события Drop (перетаскивания)."""
    item_dropped = Signal()

    def dropEvent(self, event):
        super().dropEvent(event)
        self.item_dropped.emit()


class SettingsManagerDialog(QDialog):
    """Полноценный диалог управления сеттингами."""

    setting_selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Tool)
        self.setModal(False)
        self.setWindowTitle("Менеджер сеттингов")

        self.setMinimumSize(970, 900)

        # Применяем ВАШ стиль диалогов
        self.setStyleSheet(SETTINGS_POPUP_QSS)

        self._settings = QSettings("Fabula", "RPFormatter")
        self._settings_key = "editor/settings_groups"

        # --- Построение UI ---
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # Заголовок (использует стиль DialogTitle из вашего QSS)
        title = QLabel("Управление сеттингами")
        title.setObjectName("DialogTitle")
        layout.addWidget(title)

        subtitle = QLabel("Перетаскивайте сеттинги для группировки или используйте поиск.")
        subtitle.setObjectName("FieldHint")
        layout.addWidget(subtitle)

        # Поиск
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по названию...")
        self.search.addAction(qta.icon('fa5s.search', color='#6b7280'), QLineEdit.ActionPosition.LeadingPosition)
        self.search.textChanged.connect(self._filter_tree)
        layout.addWidget(self.search)

        # Дерево сеттингов
        self.tree = SettingsTreeWidget()
        self.tree.setHeaderHidden(True)
        # Отключаем стандартные ветки-стрелочки (они некрасивые)
        self.tree.setRootIsDecorated(False)
        self.tree.setIndentation(24)
        self.tree.setAnimated(True)
        self.tree.setIconSize(QSize(18, 18))
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        # Настройки Drag and Drop
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.tree.setDropIndicatorShown(True)

        self.tree.itemDoubleClicked.connect(self._on_item_activated)
        self.tree.item_dropped.connect(self._save_groups_to_settings)
        layout.addWidget(self.tree, stretch=1)

        # Нижняя панель
        bottom_bar = QHBoxLayout()

        self.new_group_btn = QPushButton("Создать группу")
        self.new_group_btn.setObjectName("SecondaryButton")
        self.new_group_btn.setIcon(qta.icon('fa5s.folder-plus', color='#d4d4d4'))
        self.new_group_btn.setIconSize(QSize(16, 16))
        self.new_group_btn.clicked.connect(self._create_new_group)
        bottom_bar.addWidget(self.new_group_btn)

        bottom_bar.addStretch()

        self.select_btn = QPushButton("Выбрать")
        self.select_btn.setObjectName("PrimaryButton")
        self.select_btn.clicked.connect(self._on_select_clicked)
        bottom_bar.addWidget(self.select_btn)

        close_btn = QPushButton("Закрыть")
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(self.close)
        bottom_bar.addWidget(close_btn)

        layout.addLayout(bottom_bar)

        # Иконки
        self._icon_folder = qta.icon('fa5s.folder', color='#3b82f6')  # Синяя папка (акцент)
        self._icon_setting = qta.icon('fa5s.file-alt', color='#d4d4d4')  # Серый файл

        apply_panel_ui_fonts(self)

    def load_and_populate(self, settings_titles: list[str], current_key: str = ""):
        """Загружает сохраненные группы и объединяет их с актуальным списком."""
        self.tree.clear()
        saved_groups_raw = self._settings.value(self._settings_key, "")
        grouped_settings = {}

        try:
            if saved_groups_raw:
                grouped_settings = json.loads(saved_groups_raw)
        except json.JSONDecodeError:
            grouped_settings = {}

        default_group_name = None
        for group_name in grouped_settings.keys():
            if group_name.strip().lower() == "без категории":
                default_group_name = group_name
                break
        if default_group_name is None:
            default_group_name = "Без категории"

        # Слияние: новые сеттинги падают в "Без категории" (существующую, если она есть)
        saved_settings_flat = [item for sublist in grouped_settings.values() for item in sublist]
        for title in settings_titles:
            if title not in saved_settings_flat:
                grouped_settings.setdefault(default_group_name, []).append(title)

        # Удаляем из сохраненных те, которых больше нет в приложении
        for group, items in list(grouped_settings.items()):
            grouped_settings[group] = [i for i in items if i in settings_titles]

        # Построение
        for group_name, items in grouped_settings.items():
            if not items:
                continue

            group_item = QTreeWidgetItem(self.tree)
            group_item.setText(0, f" {group_name.upper()}")
            group_item.setIcon(0, self._icon_folder)
            group_item.setFlags((group_item.flags() & ~Qt.ItemIsDragEnabled) | Qt.ItemIsDropEnabled)

            font = group_item.font(0)
            font.setBold(True)
            font.setPointSize(10)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)
            group_item.setFont(0, font)
            group_item.setForeground(0, QColor("#6b7280"))

            for title in items:
                child_item = QTreeWidgetItem(group_item)
                child_item.setText(0, f" {title}")
                child_item.setIcon(0, self._icon_setting)
                child_item.setData(0, Qt.ItemDataRole.UserRole, title)
                child_item.setFlags((child_item.flags() & ~Qt.ItemIsDropEnabled) | Qt.ItemIsDragEnabled)

                if title == current_key:
                    self.tree.setCurrentItem(child_item)

        self.tree.expandAll()

    def _create_new_group(self):
        """Создает новую группу. Теперь без багов с фокусом."""
        name, ok = QInputDialog.getText(self, "Новая группа", "Название группы:")
        if ok and name.strip():
            name = name.strip()
            root = self.tree.invisibleRootItem()
            for i in range(root.childCount()):
                if root.child(i).text(0).strip().lower() == name.lower():
                    QMessageBox.warning(self, "Ошибка", "Группа с таким названием уже существует.")
                    return

            group_item = QTreeWidgetItem(self.tree)
            group_item.setText(0, f" {name.upper()}")
            group_item.setIcon(0, self._icon_folder)
            group_item.setFlags((group_item.flags() & ~Qt.ItemIsDragEnabled) | Qt.ItemIsDropEnabled)

            font = group_item.font(0)
            font.setBold(True)
            font.setPointSize(10)
            group_item.setFont(0, font)
            group_item.setForeground(0, QColor("#6b7280"))

            self._save_groups_to_settings()

    def _save_groups_to_settings(self):
        """Сериализует дерево в JSON и сохраняет в QSettings."""
        grouped_settings = {}
        root = self.tree.invisibleRootItem()

        for i in range(root.childCount()):
            group_item = root.child(i)
            group_name = group_item.text(0).strip()
            items = []
            for j in range(group_item.childCount()):
                child_item = group_item.child(j)
                items.append(child_item.text(0).strip())
            if items:
                grouped_settings[group_name] = items

        json_data = json.dumps(grouped_settings, ensure_ascii=False)
        self._settings.setValue(self._settings_key, json_data)

    def _on_select_clicked(self):
        """Обрабатывает нажатие кнопки 'Выбрать' (только для сеттингов)."""
        item = self.tree.currentItem()
        if item:
            key = item.data(0, Qt.ItemDataRole.UserRole)
            if key:
                self.setting_selected.emit(key)
                self.accept()

    def _on_item_activated(self, item: QTreeWidgetItem, column: int):
        """Обрабатывает двойной клик.

        - Если это сеттинг (есть ``UserRole``) — выбирает его.
        - Если это группа — открывает диалог переименования.
        """
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key:
            self.setting_selected.emit(key)
            self.accept()
        else:
            self._rename_group(item)

    def _rename_group(self, group_item: QTreeWidgetItem):
        """Переименовывает группу с проверкой уникальности (без учета регистра)."""
        old_name = group_item.text(0).strip()

        new_name, ok = QInputDialog.getText(
            self,
            "Переименовать группу",
            "Новое название группы:",
            text=old_name,
        )
        if not ok:
            return

        new_name = new_name.strip()
        if not new_name:
            return

        # Нет смысла переименовывать в то же самое (без учета регистра)
        if new_name.lower() == old_name.lower():
            return

        # Проверка уникальности среди соседних групп
        root = self.tree.invisibleRootItem()
        for i in range(root.childCount()):
            sibling = root.child(i)
            if sibling is group_item:
                continue
            if sibling.text(0).strip().lower() == new_name.lower():
                QMessageBox.warning(
                    self, "Ошибка",
                    "Группа с таким названием уже существует."
                )
                return

        group_item.setText(0, f" {new_name.upper()}")
        self._save_groups_to_settings()

    def _filter_tree(self, query: str):
        """Поиск по дереву (отключает DnD во время поиска)."""
        query = query.lower().strip()
        self.tree.setDragEnabled(not bool(query))
        self.tree.setAcceptDrops(not bool(query))

        root = self.tree.invisibleRootItem()
        for i in range(root.childCount()):
            group_item = root.child(i)
            group_matches = query in group_item.text(0).lower()
            visible_children = 0

            for j in range(group_item.childCount()):
                child_item = group_item.child(j)
                child_matches = query in child_item.text(0).lower()

                if group_matches or child_matches or not query:
                    child_item.setHidden(False)
                    visible_children += 1
                else:
                    child_item.setHidden(True)

            group_item.setHidden(visible_children == 0)
            if query and visible_children > 0:
                group_item.setExpanded(True)
