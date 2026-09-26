"""Утилита для чтения JSON-структур из ``QSettings``.

Этот модуль не хранилище в полном смысле — это общий помощник,
которым пользуются другие сторы (``CharactersStore``, ``TabDraftsStore``)
при миграции данных из реестра.
"""

from __future__ import annotations

import json

from PySide6.QtCore import QSettings


def load_json_dict(settings: QSettings, key: str) -> dict:
    """Читает словарь из ключа ``QSettings``.

    QSettings в разных версиях и на разных платформах возвращает
    либо строку (JSON), либо уже готовый dict. Функция нормализует
    оба случая.

    Args:
        settings: Экземпляр ``QSettings``.
        key: Ключ, под которым лежат данные.

    Returns:
        Словарь. Пустой, если ключа нет, значение пустое, JSON
        повреждён или содержит не-dict.
    """
    raw = settings.value(key)
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}