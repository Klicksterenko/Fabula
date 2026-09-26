"""Диалог выбора ранее собранного RP-текста.

Открывается из :func:`~rpformatter.features.history.api.show_history_dialog`
по :kbd:`Ctrl+H` в редакторе. Показывает список последних сборок
слева и предпросмотр выбранной справа. Две кнопки действия:

- **«Загрузить в поле»** — заменить текущий текст редактора на
  выбранную сборку.
- **«Скопировать»** — положить выбранную сборку в буфер обмена,
  не трогая редактор.

Третий вариант — двойной клик по строке — делает то же, что и
«Загрузить в поле».

Диалог модальный: пока он открыт, работать с редактором нельзя.
Это сделано сознательно: пользователь либо откатывается к старой
версии, либо закрывает диалог и продолжает работу.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme import CHARACTERS_QSS, EDITOR_QSS, HISTORY_DIALOG_QSS
from rpformatter.core.stores.build_history_store import BuildHistoryStore

_PREVIEW_MAX_LINE = 90
"""Максимальная длина первой строки в списке, символы.

Полный текст сборки может быть очень длинным — в списке показывается
только первая строка, обрезанная до этого лимита с многоточием.
"""


class HistoryDialog(QDialog):
    """Диалог выбора ранее собранного RP-текста.

    Слева — список сборок с нумерацией и обрезанной первой строкой.
    Справа — предпросмотр полного текста выбранной сборки. Обе части
    разделены :class:`~PySide6.QtWidgets.QSplitter`, размер можно
    менять перетаскиванием.

    Диалог не хранит данные сам: он берёт их из
    :class:`~rpformatter.core.stores.build_history_store.BuildHistoryStore`
    при создании. После закрытия данные не меняются — диалог только
    читает.
    """

    def __init__(
            self,
            parent: QWidget | None,
            history_store: BuildHistoryStore,
            output: QTextEdit,
    ):
        """Создаёт диалог и наполняет список сборок.

        Список заполняется сразу, первый элемент выделяется
        автоматически — чтобы пользователь видел предпросмотр первой
        сборки, не делая лишний клик.

        Args:
            parent: Родительский виджет.
            history_store: Стор истории. Обычно уже проверен на
                непустоту вызывающим кодом — здесь без проверок.
            output: Редактор, в который будет загружена выбранная
                сборка при нажатии «Загрузить в поле».
        """
        super().__init__(parent)
        self._store = history_store
        self._output = output

        self.setWindowTitle("История сборок (последние 10)")
        self.resize(900, 580)
        self.setStyleSheet(HISTORY_DIALOG_QSS)

        layout = QVBoxLayout(self)

        title = QLabel("История сборок")
        title.setObjectName("history_dialog_title")
        subtitle = QLabel("Выберите вариант и нажмите «Загрузить», чтобы откатиться к нему.")
        subtitle.setObjectName("history_dialog_subtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        splitter = QSplitter(Qt.Orientation.Vertical)

        self._list = QListWidget()
        self._list.setObjectName("rp_history_list")
        self._list.setStyleSheet(CHARACTERS_QSS.replace("#rp_char_list", "#rp_history_list"))
        self._list.setFont(QFont("Bahnschrift", 12))
        self._list.currentItemChanged.connect(self._on_current_changed)
        self._list.itemDoubleClicked.connect(lambda _item: self._load_selected())

        self._preview = QTextEdit()
        self._preview.setReadOnly(True)
        self._preview.setObjectName("rp_history_preview")
        self._preview.setFont(QFont("Bahnschrift", 14))
        self._preview.setPlaceholderText("Предпросмотр выбранной сборки")
        self._preview.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self._preview.setStyleSheet(EDITOR_QSS.replace("#rp_output", "#rp_history_preview"))

        splitter.addWidget(self._list)
        splitter.addWidget(self._preview)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        layout.addWidget(splitter, stretch=1)

        layout.addWidget(self._build_buttons())

        self._populate()
        self._list.setCurrentRow(0)
        self._update_preview()

    # ------------------------------------------------------------------
    # Наполнение
    # ------------------------------------------------------------------

    def _populate(self) -> None:
        """Наполняет список сборок.

        Каждая сборка показывается как ``N. <первая строка>``, где
        ``N`` — номер от 1 (самая свежая) до 10 (самая старая).
        Первая строка обрезается до :data:`_PREVIEW_MAX_LINE` символов
        с многоточием, если длиннее.

        Полный текст сборки сохраняется в ``UserRole`` — извлекается
        через :meth:`_selected_text` для предпросмотра и загрузки.
        """
        role = Qt.ItemDataRole.UserRole
        for index, text in enumerate(self._store.get_history(), start=1):
            lines = text.splitlines()
            first_line = lines[0] if lines else text
            short = first_line[:_PREVIEW_MAX_LINE] + ("..." if len(first_line) > _PREVIEW_MAX_LINE else "")
            item = QListWidgetItem(f"{index}. {short}")
            item.setData(role, text)
            self._list.addItem(item)

    # ------------------------------------------------------------------
    # Кнопки
    # ------------------------------------------------------------------

    def _build_buttons(self) -> QDialogButtonBox:
        """Создаёт панель кнопок.

        Порядок кнопок слева направо: «Загрузить в поле» (основное
        действие), «Скопировать» (вспомогательное), «Закрыть».
        Первые две добавляются вручную — у них нестандартные роли.

        Returns:
            Готовая панель кнопок, подключённая к обработчикам.
        """
        buttons = QDialogButtonBox()
        load_btn = buttons.addButton("Загрузить в поле", QDialogButtonBox.ButtonRole.AcceptRole)
        copy_btn = buttons.addButton("Скопировать", QDialogButtonBox.ButtonRole.ActionRole)
        buttons.addButton(QDialogButtonBox.StandardButton.Close)

        load_btn.clicked.connect(self._load_selected)
        copy_btn.clicked.connect(self._copy_selected)
        buttons.rejected.connect(self.reject)
        return buttons

    # ------------------------------------------------------------------
    # Действия
    # ------------------------------------------------------------------

    def _selected_text(self) -> str:
        """Возвращает полный текст выделенной сборки.

        Извлекает значение из ``UserRole`` текущего элемента списка.
        Если ничего не выбрано или в роли лежит не строка — пустая
        строка. Вызывающий код проверяет на пустоту сам.

        Returns:
            Полный текст сборки или пустая строка.
        """
        item = self._list.currentItem()
        if item is None:
            return ""
        value = item.data(Qt.ItemDataRole.UserRole)
        return value if isinstance(value, str) else ""

    def _on_current_changed(self, _current, _previous) -> None:
        """Обновляет предпросмотр при смене выделения.

        Аргументы не используются — предпросмотр берёт текст из
        текущего элемента через :meth:`_selected_text`.
        """
        self._update_preview()

    def _update_preview(self) -> None:
        """Показывает текст выбранной сборки справа."""
        self._preview.setPlainText(self._selected_text())

    def _load_selected(self) -> None:
        """Загружает выбранную сборку в редактор и закрывает диалог.

        Текст заменяет текущее содержимое ``output``. Курсор
        переносится в конец — так пользователь сразу видит конец
        текста и может продолжать печатать.

        Диалог закрывается с кодом ``Accepted``, и вызывающий
        код (если ему нужно) может отреагировать на это. Сейчас
        никто не реагирует, но контракт сохранён.
        """
        text = self._selected_text()
        if not text.strip():
            return
        self._output.setPlainText(text)
        self._output.setFocus()
        cursor = self._output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self._output.setTextCursor(cursor)
        self.accept()

    def _copy_selected(self) -> None:
        """Копирует выбранную сборку в буфер обмена.

        Диалог не закрывается — пользователь может скопировать
        несколько сборок подряд или потом нажать «Загрузить».
        """
        text = self._selected_text()
        if not text.strip():
            return
        QApplication.clipboard().setText(text)
