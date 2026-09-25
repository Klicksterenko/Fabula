from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QTextEdit, QWidget

from rpformatter.core.stores.build_history_store import BuildHistoryStore

from .ui.dialogs.history_dialog import HistoryDialog


def add_to_history(store: BuildHistoryStore | None, text: str) -> None:
    """Добавляет собранный текст в историю сборок."""
    if store is None:
        return
    store.add(text)


def show_history_dialog(
    parent: QWidget,
    store: BuildHistoryStore | None,
    output_editor: QTextEdit,
) -> None:
    """Открывает диалог выбора записи из истории."""
    if store is None:
        return
    if not store.get_history():
        QMessageBox.information(parent, "История", "История сборок пока пустая.")
        return

    HistoryDialog(parent=parent, history_store=store, output=output_editor).exec()