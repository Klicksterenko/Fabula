"""История последних собранных RP-текстов.

Хранит не более :attr:`BuildHistoryStore.MAX_ITEMS` записей. Новые
добавляются в начало, старые вытесняются. Используется в диалоге
истории сборок (Ctrl+H) для отката к предыдущим вариантам текста.
"""

from __future__ import annotations

import json

from PySide6.QtCore import QSettings


class BuildHistoryStore:
    """Кольцевой буфер последних сборок.

    Формат хранения — JSON-массив строк под ключом ``build_history``.
    Читается и пишется целиком при каждой операции; при десяти записях
    это пренебрежимо дешево.
    """

    ORG = "RPFormatter"
    APP = "App"
    KEY = "build_history"
    MAX_ITEMS = 10

    def __init__(self, settings: QSettings | None = None):
        """Загружает историю из ``QSettings``.

        Args:
            settings: Опциональный ``QSettings``. Если не передан —
                создаётся со стандартными ``ORG`` и ``APP``.
        """
        self._settings = settings or QSettings(self.ORG, self.APP)
        self._history: list[str] = self._load()

    def _load(self) -> list[str]:
        """Читает историю из хранилища.

        Поддерживает два формата: список (артефакт старых версий
        ``QSettings``) и JSON-строку. Пустые элементы отбрасываются,
        список обрезается до ``MAX_ITEMS``.

        Returns:
            Список строк в порядке от новых к старым.
        """
        raw_history = self._settings.value(self.KEY, "[]")
        if isinstance(raw_history, list):
            return [str(item) for item in raw_history if str(item).strip()][: self.MAX_ITEMS]

        try:
            parsed = json.loads(raw_history)
        except (TypeError, ValueError, json.JSONDecodeError):
            return []

        if not isinstance(parsed, list):
            return []

        cleaned = [str(item) for item in parsed if isinstance(item, str) and item.strip()]
        return cleaned[: self.MAX_ITEMS]

    def _save(self) -> None:
        """Записывает историю в ``QSettings`` как JSON."""
        self._settings.setValue(self.KEY, json.dumps(self._history, ensure_ascii=False))

    def get_history(self) -> list[str]:
        """Возвращает копию истории.

        Копия, а не ссылка: вызывающий код не должен случайно мутировать
        внутренний список стора.
        """
        return list(self._history)

    def add(self, text: str) -> None:
        """Добавляет текст в начало истории.

        Пустые строки игнорируются. Если записей стало больше
        ``MAX_ITEMS`` — самые старые отбрасываются.

        Args:
            text: Собранный и оттипографированный текст.
        """
        cleaned = (text or "").strip()
        if not cleaned:
            return
        self._history.insert(0, cleaned)
        self._history = self._history[: self.MAX_ITEMS]
        self._save()