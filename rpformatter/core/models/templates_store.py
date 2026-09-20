from __future__ import annotations

import json
from typing import List, Dict, Optional

from PySide6.QtCore import QSettings


class TemplatesStore:
    """Хранилище шаблонов текста для RP."""

    ORG = "RPFormatter"
    APP = "App"
    TEMPLATES_KEY = "rp_templates"

    def __init__(self, settings: QSettings | None = None):
        self._settings = settings or QSettings(self.ORG, self.APP)
        self._templates: List[Dict[str, str]] = []
        self._load()

    def _load(self) -> None:
        data = self._settings.value(self.TEMPLATES_KEY)
        if data and isinstance(data, str):
            try:
                loaded = json.loads(data)
                if isinstance(loaded, list):
                    self._templates = loaded
                else:
                    self._templates = []
            except json.JSONDecodeError:
                self._templates = []
        else:
            self._templates = []

    def _save(self) -> None:
        self._settings.setValue(self.TEMPLATES_KEY, json.dumps(self._templates, ensure_ascii=False))

    def get_all(self) -> List[Dict[str, str]]:
        """Возвращает копию списка шаблонов."""
        return self._templates.copy()

    def get(self, name: str) -> Optional[Dict[str, str]]:
        for tmpl in self._templates:
            if tmpl["name"] == name:
                return tmpl.copy()
        return None

    def add(self, name: str, text: str) -> bool:
        name = name.strip()
        if not name:
            return False
        for tmpl in self._templates:
            if tmpl["name"] == name:
                return False
        self._templates.append({"name": name, "text": text})
        self._save()
        return True

    def update(self, old_name: str, new_name: str, new_text: str) -> bool:
        old_name = old_name.strip()
        new_name = new_name.strip()
        if not old_name or not new_name:
            return False
        for i, tmpl in enumerate(self._templates):
            if tmpl["name"] == old_name:
                if new_name != old_name:
                    for other in self._templates:
                        if other["name"] == new_name:
                            return False
                self._templates[i] = {"name": new_name, "text": new_text}
                self._save()
                return True
        return False

    def delete(self, name: str) -> bool:
        name = name.strip()
        original_len = len(self._templates)
        self._templates = [tmpl for tmpl in self._templates if tmpl["name"] != name]
        if len(self._templates) != original_len:
            self._save()
            return True
        return False

    def move_up(self, name: str) -> bool:
        for i, tmpl in enumerate(self._templates):
            if tmpl["name"] == name and i > 0:
                self._templates[i], self._templates[i - 1] = self._templates[i - 1], self._templates[i]
                self._save()
                return True
        return False

    def move_down(self, name: str) -> bool:
        for i, tmpl in enumerate(self._templates):
            if tmpl["name"] == name and i < len(self._templates) - 1:
                self._templates[i], self._templates[i + 1] = self._templates[i + 1], self._templates[i]
                self._save()
                return True
        return False

    def set_order(self, ordered_names: List[str]) -> bool:
        new_order = []
        for name in ordered_names:
            for tmpl in self._templates:
                if tmpl["name"] == name:
                    new_order.append(tmpl)
                    break
        if len(new_order) == len(self._templates):
            self._templates = new_order
            self._save()
            return True
        return False
