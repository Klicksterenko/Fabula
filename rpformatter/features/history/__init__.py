"""История последних собранных RP-текстов.

Фича хранит до десяти последних сборок и позволяет откатиться к
любой из них. Публичный API — две функции в :mod:`~rpformatter.features.history.api`:

- :func:`~rpformatter.features.history.api.add_to_history` — сохранить
  результат сборки.
- :func:`~rpformatter.features.history.api.show_history_dialog` —
  открыть диалог выбора.

Обе обёрнуты в :class:`BuildHistoryStore`, который хранит данные в
``QSettings``. Фича минимальна: своего домена и сервисов нет, только
публичный API и диалог.
"""

from .api import add_to_history, show_history_dialog

__all__ = ["add_to_history", "show_history_dialog"]
