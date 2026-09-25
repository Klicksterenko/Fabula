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


class HistoryDialog(QDialog):
    """Диалог выбора ранее собранного RP-текста."""

    def __init__(
        self,
        parent: QWidget | None,
        history_store: BuildHistoryStore,
        output: QTextEdit,
    ):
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
        item = self._list.currentItem()
        if item is None:
            return ""
        value = item.data(Qt.ItemDataRole.UserRole)
        return value if isinstance(value, str) else ""

    def _on_current_changed(self, _current, _previous) -> None:
        self._update_preview()

    def _update_preview(self) -> None:
        self._preview.setPlainText(self._selected_text())

    def _load_selected(self) -> None:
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
        text = self._selected_text()
        if not text.strip():
            return
        QApplication.clipboard().setText(text)