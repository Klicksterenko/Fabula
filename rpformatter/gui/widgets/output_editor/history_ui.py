# output_editor/history_ui.py
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget, QTextEdit

from rpformatter.gui.dialogs.history_dialog import HistoryDialog


def add_to_history(history_store, text: str) -> None:
    """
    Безопасно добавляет текст в хранилище истории.

    :param history_store: объект хранилища (должен иметь метод add)
    :param text: текст для сохранения
    """
    if history_store is None:
        return

    add_method = getattr(history_store, "add", None)
    if callable(add_method):
        add_method(text)


def show_history_dialog(
    parent: QWidget,
    history_store,
    output_editor: QTextEdit,
) -> None:
    """
    Отображает диалог с историей сборок.

    :param parent: родительский виджет для диалога
    :param history_store: объект хранилища истории (с методом get_history)
    :param output_editor: редактор, в который будет вставлен выбранный текст
    """
    if history_store is None:
        return

    get_history = getattr(history_store, "get_history", None)
    history = get_history() if callable(get_history) else []

    if not history:
        QMessageBox.information(parent, "История", "История сборок пока пустая.")
        return

    dialog = HistoryDialog(
        parent=parent,
        history_store=history_store,
        output=output_editor,
    )
    dialog.exec()
