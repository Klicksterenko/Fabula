"""Вкладка управления шаблонами.

Внутри попапа шаблонов (:class:`~rpformatter.features.templates.ui.templates_popup.TemplatesPopup`)
это вторая вкладка — «Управление». Показывает список всех шаблонов,
позволяет создавать, редактировать, удалять и менять порядок.

Порядок шаблонов важен: во вкладке «Выбор шаблона» они отображаются
в том же порядке, и пользователь привыкает к расположению часто
используемых. Порядок можно менять двумя способами:

- Кнопками «Вверх» / «Вниз».
- Drag & drop прямо в списке.

Оба способа идут через один и тот же метод стора — :meth:`TemplatesStore.set_order`.

Вкладка пассивна: она не хранит данные, а работает напрямую с
:class:`~rpformatter.core.stores.templates_store.TemplatesStore`.
Сигнал :attr:`ManageTemplatesTab.changed` сообщает родителю, что
список изменился — чтобы вкладка выбора могла перечитать данные.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.stores.templates_store import TemplatesStore
from rpformatter.features.editor.ui.dialogs.template_edit_dialog import TemplateEditDialog


class ManageTemplatesTab(QWidget):
    """Вкладка управления шаблонами: список, CRUD, сортировка.

    Список поддерживает внутренний drag & drop: перетаскивание строки
    меняет порядок шаблонов в сторе. Изменения через кнопки и через
    drag & drop эквивалентны и эмитят :attr:`changed`.
    """

    changed = Signal()
    """Список шаблонов изменился: добавлен, удалён, переименован
    или переупорядочен. Вкладка выбора подписана на этот сигнал
    и перестраивает свой список."""

    def __init__(self, templates_store: TemplatesStore, parent: QWidget | None = None) -> None:
        """Создаёт вкладку и заполняет список.

        Args:
            templates_store: Стор шаблонов.
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self._store = templates_store
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        """Собирает список и панель кнопок под ним.

        Список настраивается на внутренний drag & drop: принимает
        перетаскивания только из себя, отображает индикатор вставки.
        После перетаскивания сигнал ``rowsMoved`` вызывает
        :meth:`_on_rows_moved`, который синхронизирует порядок со
        стором.
        """
        layout = QVBoxLayout(self)

        self._list = QListWidget()
        self._list.setDragEnabled(True)
        self._list.setAcceptDrops(True)
        self._list.setDropIndicatorShown(True)
        self._list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self._list.model().rowsMoved.connect(self._on_rows_moved)
        layout.addWidget(self._list)

        buttons = QHBoxLayout()
        for label, handler in (
                ("Добавить", self._add),
                ("Редактировать", self._edit),
                ("Удалить", self._delete),
                ("Вверх", self._move_up),
                ("Вниз", self._move_down),
        ):
            btn = QPushButton(label)
            btn.clicked.connect(handler)
            buttons.addWidget(btn)
        buttons.addStretch(1)
        layout.addLayout(buttons)

    # ---------------------------------------------------------- публичное

    def refresh(self) -> None:
        """Перестраивает список из данных стора.

        Вызывается после каждого изменения (создание, удаление,
        переименование, сортировка), чтобы список отражал актуальное
        состояние. Полный данные шаблона сохраняются в ``UserRole`` —
        извлекаются в :meth:`_current` для последующих операций.
        """
        self._list.clear()
        for tmpl in self._store.get_all():
            item = QListWidgetItem(tmpl["name"])
            item.setData(Qt.ItemDataRole.UserRole, tmpl)
            self._list.addItem(item)

    # ---------------------------------------------------------- CRUD

    def _current(self) -> tuple[int, dict | None]:
        """Возвращает индекс и данные выделенного шаблона.

        Returns:
            Кортеж ``(row, template)``. ``(-1, None)``, если ничего
            не выбрано.
        """
        item = self._list.currentItem()
        if item is None:
            return -1, None
        return self._list.row(item), item.data(Qt.ItemDataRole.UserRole)

    def _add(self) -> None:
        """Открывает диалог создания шаблона.

        Название должно быть непустым и уникальным. После успешного
        добавления список перестраивается и эмитится :attr:`changed`.
        """
        dlg = TemplateEditDialog(parent=self)
        if not dlg.exec():
            return
        name, text = dlg.get_data()
        if not name:
            QMessageBox.warning(self, "Ошибка", "Название не может быть пустым.")
            return
        if not self._store.add(name, text):
            QMessageBox.warning(self, "Ошибка", f"Шаблон с именем '{name}' уже существует.")
            return
        self.refresh()
        self.changed.emit()

    def _edit(self) -> None:
        """Открывает диалог редактирования выбранного шаблона.

        Переименование проверяется на уникальность. Если новое имя
        занято другим шаблоном — операция отклоняется.
        """
        _, tmpl = self._current()
        if tmpl is None:
            QMessageBox.information(self, "Редактирование", "Выберите шаблон.")
            return

        old_name = tmpl["name"]
        dlg = TemplateEditDialog(old_name, tmpl["text"], parent=self)
        if not dlg.exec():
            return
        new_name, new_text = dlg.get_data()
        if not new_name:
            QMessageBox.warning(self, "Ошибка", "Название не может быть пустым.")
            return
        if not self._store.update(old_name, new_name, new_text):
            QMessageBox.warning(
                self,
                "Ошибка",
                f"Не удалось обновить шаблон. Возможно, имя '{new_name}' уже занято.",
            )
            return
        self.refresh()
        self.changed.emit()

    def _delete(self) -> None:
        """Удаляет выбранный шаблон после подтверждения.

        Удаление необратимо — шаблон стирается из стора. Если тот же
        шаблон был выбран в другой вкладке, там он исчезнет из списка
        после сигнала :attr:`changed`.
        """
        _, tmpl = self._current()
        if tmpl is None:
            QMessageBox.information(self, "Удаление", "Выберите шаблон.")
            return
        reply = QMessageBox.question(
            self,
            "Удалить шаблон",
            f"Удалить шаблон '{tmpl['name']}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._store.delete(tmpl["name"])
        self.refresh()
        self.changed.emit()

    def _move_up(self) -> None:
        """Перемещает выбранный шаблон на одну позицию вверх.

        Игнорируется, если шаблон уже первый или ничего не выбрано.
        После перемещения выделение переносится на новую позицию —
        чтобы пользователь мог нажимать «Вверх» несколько раз подряд.
        """
        idx, tmpl = self._current()
        if idx <= 0 or tmpl is None:
            return
        self._store.move_up(tmpl["name"])
        self.refresh()
        self._list.setCurrentRow(idx - 1)
        self.changed.emit()

    def _move_down(self) -> None:
        """Перемещает выбранный шаблон на одну позицию вниз.

        Игнорируется, если шаблон уже последний или ничего не выбрано.
        После перемещения выделение переносится на новую позицию.
        """
        idx, tmpl = self._current()
        if tmpl is None or idx >= self._list.count() - 1:
            return
        self._store.move_down(tmpl["name"])
        self.refresh()
        self._list.setCurrentRow(idx + 1)
        self.changed.emit()

    def _on_rows_moved(self) -> None:
        """Синхронизирует порядок шаблонов со стором после drag & drop.

        Собирает имена шаблонов из списка в текущем порядке и передаёт
        в :meth:`TemplatesStore.set_order`. Если список содержит
        не все шаблоны (что теоретически невозможно, но лучше
        перестраховаться), стор откажет — порядок останется прежним.
        """
        new_order = [
            self._list.item(i).data(Qt.ItemDataRole.UserRole)["name"]
            for i in range(self._list.count())
        ]
        self._store.set_order(new_order)
        self.changed.emit()
