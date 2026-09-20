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
)

from rpformatter.core.models.build_history_store import BuildHistoryStore
from rpformatter.gui.theme import CHARACTERS_QSS, EDITOR_QSS, HISTORY_DIALOG_QSS
from rpformatter.gui.widgets.smart_text_editor import SmartTextEdit


class HistoryDialog(QDialog):
    """Dialog for selecting previously built RP texts."""

    def __init__(self, parent: QDialog | None, history_store: BuildHistoryStore, output):
        super().__init__(parent)

        self._history_store = history_store
        self._output = output

        self.setWindowTitle("История сборок (последние 10)")
        self.resize(900, 580)

        layout = QVBoxLayout(self)

        title = QLabel("История сборок")
        title.setObjectName("history_dialog_title")
        subtitle = QLabel("Выберите вариант и нажмите «Загрузить», чтобы откатиться к нему.")
        subtitle.setObjectName("history_dialog_subtitle")
        self.setStyleSheet(HISTORY_DIALOG_QSS)

        layout.addWidget(title)
        layout.addWidget(subtitle)

        splitter = QSplitter(Qt.Orientation.Vertical)

        history_list = QListWidget()
        history_list.setObjectName("rp_history_list")
        history_list.setStyleSheet(
            CHARACTERS_QSS.replace("#rp_char_list", "#rp_history_list")
        )
        history_list.setFont(QFont("Bahnschrift", 12))

        preview = SmartTextEdit()
        preview.setReadOnly(True)
        preview.setObjectName("rp_history_preview")
        preview.setFont(QFont("Bahnschrift", 14))
        preview.setPlaceholderText("Предпросмотр выбранной сборки")
        preview.setLineWrapMode(QTextEdit.WidgetWidth)
        # Keep same look as output editor
        preview.setStyleSheet(
            EDITOR_QSS.replace("#rp_output", "#rp_history_preview")
        )

        role = Qt.ItemDataRole.UserRole
        history = self._history_store.get_history()
        for index, text in enumerate(history, start=1):
            first_line = text.splitlines()[0] if text.splitlines() else text
            short_line = first_line[:90] + ("..." if len(first_line) > 90 else "")
            item = QListWidgetItem(f"{index}. {short_line}")
            item.setData(role, text)
            history_list.addItem(item)

        def _selected_text() -> str:
            item = history_list.currentItem()
            if item is None:
                return ""
            stored_text = item.data(role)
            return stored_text if isinstance(stored_text, str) else ""

        def _update_preview():
            item = history_list.currentItem()
            if item is None:
                preview.clear()
                return
            stored_text = item.data(role)
            preview.setPlainText(stored_text if isinstance(stored_text, str) else "")

        history_list.currentItemChanged.connect(
            lambda current, previous: _update_preview()
        )

        history_list.setCurrentRow(0)
        _update_preview()

        splitter.addWidget(history_list)
        splitter.addWidget(preview)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        layout.addWidget(splitter, stretch=1)

        buttons = QDialogButtonBox()
        btn_load = buttons.addButton(
            "Загрузить в поле", QDialogButtonBox.ButtonRole.AcceptRole
        )
        btn_copy = buttons.addButton(
            "Скопировать", QDialogButtonBox.ButtonRole.ActionRole
        )
        buttons.addButton(QDialogButtonBox.StandardButton.Close)

        def _load_selected_and_close():
            text = _selected_text()
            if not text.strip():
                return
            self._output.setPlainText(text)
            self._output.setFocus()
            cursor = self._output.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self._output.setTextCursor(cursor)
            self.accept()

        def _copy_selected():
            text = _selected_text()
            if not text.strip():
                return
            QApplication.clipboard().setText(text)

        btn_load.clicked.connect(_load_selected_and_close)
        btn_copy.clicked.connect(_copy_selected)
        history_list.itemDoubleClicked.connect(lambda item: _load_selected_and_close())

        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)

        layout.addWidget(buttons)

