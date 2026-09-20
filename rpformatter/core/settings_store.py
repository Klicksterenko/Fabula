"""Чтение вложенных структур из QSettings (JSON-строка или legacy dict)."""

import json

from PySide6.QtCore import QSettings


def load_json_dict(settings: QSettings, key: str) -> dict:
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

