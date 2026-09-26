"""Публичный API фичи истории.

Две функции, обе — тонкие обёртки над
:class:`~rpformatter.core.stores.build_history_store.BuildHistoryStore`
и диалогом. Такой слой нужен, чтобы внешний код (в первую очередь
:class:`~rpformatter.features.editor.ui.widgets.output_editor.OutputEditor`)
импортировал два понятных имени, а не разбирался, где лежит стор,
где диалог и как их связать.

Защитные проверки на ``None`` и пустую историю сделаны в одном месте —
вызывающий код не должен думать об этих состояниях.
"""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QTextEdit, QWidget

from rpformatter.core.stores.build_history_store import BuildHistoryStore
from .ui.dialogs.history_dialog import HistoryDialog


def add_to_history(store: BuildHistoryStore | None, text: str) -> None:
    """Добавляет собранный текст в историю сборок.

    Обёртка над :meth:`~rpformatter.core.stores.build_history_store.BuildHistoryStore.add`.
    Пустой ``store`` игнорируется: редактор может работать без
    истории (например, в тестах или при первой инициализации),
    и это не должно ломать сохранение.

    Стор сам обрезает пустые тексты и ограничивает размер
    десятью записями — здесь дублирующих проверок нет.

    Args:
        store: Стор истории или ``None``, если история недоступна.
        text: Финальный текст сборки. Пустая строка игнорируется
            на уровне стора.
    """
    if store is None:
        return
    store.add(text)


def show_history_dialog(
        parent: QWidget,
        store: BuildHistoryStore | None,
        output_editor: QTextEdit,
) -> None:
    """Открывает диалог выбора записи из истории.

    Перед открытием проверяет, есть ли что показывать: если история
    пуста, выводит информационное сообщение вместо пустого диалога.
    Так пользователь сразу понимает, почему не открылось окно,
    и не думает, что нажатие не сработало.

    Диалог модальный — ``exec()`` блокирует вызывающий код до
    закрытия. После закрытия с кодом ``Accepted`` выбранный текст
    уже вставлен в ``output_editor`` — диалог делает это сам
    (см. :meth:`~rpformatter.features.history.ui.dialogs.history_dialog.HistoryDialog._load_selected`).

    Args:
        parent: Родительский виджет для диалога.
        store: Стор истории или ``None``, если история недоступна.
        output_editor: Редактор, в который будет загружен выбранный
            текст при нажатии «Загрузить в поле».
    """
    if store is None:
        return
    if not store.get_history():
        QMessageBox.information(parent, "История", "История сборок пока пустая.")
        return

    HistoryDialog(parent=parent, history_store=store, output=output_editor).exec()
