from __future__ import annotations

import json

from PySide6.QtCore import QSettings


class BuildHistoryStore:
    """Persistent store for the last built RP texts (max 10)."""

    ORG = "RPFormatter"
    APP = "App"
    KEY = "build_history"
    MAX_ITEMS = 10

    def __init__(self, settings: QSettings | None = None):
        self._settings = settings or QSettings(self.ORG, self.APP)
        self._history: list[str] = self._load()

    def _load(self) -> list[str]:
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
        self._settings.setValue(self.KEY, json.dumps(self._history, ensure_ascii=False))

    def get_history(self) -> list[str]:
        return list(self._history)

    def add(self, text: str) -> None:
        cleaned = (text or "").strip()
        if not cleaned:
            return
        self._history.insert(0, cleaned)
        self._history = self._history[: self.MAX_ITEMS]
        self._save()

