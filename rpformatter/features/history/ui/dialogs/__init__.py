"""Диалоги фичи истории.

Пока один — :class:`~rpformatter.features.history.ui.dialogs.history_dialog.HistoryDialog`.
Реэкспорт нужен, чтобы внешние импорты не зависели от имени файла:
если внутренняя раскладка изменится, обновлять надо только этот
модуль.
"""

from .history_dialog import HistoryDialog

__all__ = ["HistoryDialog"]
