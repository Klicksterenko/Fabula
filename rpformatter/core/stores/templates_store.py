"""Хранилище шаблонов RP-текста.

Шаблон — это пара «название → текст с плейсхолдерами». Плейсхолдеры
вида ``{Character}``, ``{Character2}``, ``{CurrentCharacter}`` подставляются
при вставке шаблона в редактор (см. :mod:`rpformatter.features.templates`).

Хранение — JSON-список под ключом ``rp_templates`` в ``QSettings``.
Порядок шаблонов сохраняется и может быть изменён пользователем
(стрелки «вверх/вниз» и drag&drop в диалоге управления).
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional

from PySide6.QtCore import QSettings


class TemplatesStore:
    """Список шаблонов с базовым CRUD и изменением порядка.

    Каждый шаблон — словарь с ключами ``"name"`` и ``"text"``. Названия
    уникальны: попытка добавить или переименовать в существующее имя
    отклоняется.
    """

    ORG = "RPFormatter"
    APP = "App"
    TEMPLATES_KEY = "rp_templates"

    def __init__(self, settings: QSettings | None = None):
        """Загружает шаблоны из ``QSettings``.

        Args:
            settings: Опциональный ``QSettings``. Если не передан —
                создаётся со стандартными ``ORG`` и ``APP``.
        """
        self._settings = settings or QSettings(self.ORG, self.APP)
        self._templates: List[Dict[str, str]] = []
        self._load()

    def _load(self) -> None:
        """Читает шаблоны из ``QSettings``.

        Если JSON повреждён или содержит не-список — устанавливает
        пустой список. Это безопаснее, чем поднимать исключение:
        пользователь просто увидит пустой список шаблонов.
        """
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
        """Пишет шаблоны в ``QSettings`` как JSON."""
        self._settings.setValue(
            self.TEMPLATES_KEY,
            json.dumps(self._templates, ensure_ascii=False),
        )

    # ================================================================
    # Чтение
    # ================================================================

    def get_all(self) -> List[Dict[str, str]]:
        """Возвращает копию списка шаблонов в текущем порядке."""
        return self._templates.copy()

    def get(self, name: str) -> Optional[Dict[str, str]]:
        """Возвращает копию шаблона по имени или ``None``."""
        for tmpl in self._templates:
            if tmpl["name"] == name:
                return tmpl.copy()
        return None

    # ================================================================
    # Изменение
    # ================================================================

    def add(self, name: str, text: str) -> bool:
        """Добавляет шаблон.

        Имя обрезается по краям. Пустое имя или дубликат существующего
        отклоняются.

        Returns:
            ``True``, если шаблон добавлен.
        """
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
        """Обновляет шаблон: переименование и/или замена текста.

        Если новое имя совпадает с существующим (не считая самого
        обновляемого шаблона) — операция отклоняется.

        Returns:
            ``True``, если шаблон был найден и обновлён.
        """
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
        """Удаляет шаблон по имени.

        Returns:
            ``True``, если шаблон был найден и удалён.
        """
        name = name.strip()
        original_len = len(self._templates)
        self._templates = [tmpl for tmpl in self._templates if tmpl["name"] != name]
        if len(self._templates) != original_len:
            self._save()
            return True
        return False

    # ================================================================
    # Порядок
    # ================================================================

    def move_up(self, name: str) -> bool:
        """Перемещает шаблон на одну позицию вверх.

        Returns:
            ``True``, если шаблон найден и не был первым.
        """
        for i, tmpl in enumerate(self._templates):
            if tmpl["name"] == name and i > 0:
                self._templates[i], self._templates[i - 1] = (
                    self._templates[i - 1],
                    self._templates[i],
                )
                self._save()
                return True
        return False

    def move_down(self, name: str) -> bool:
        """Перемещает шаблон на одну позицию вниз.

        Returns:
            ``True``, если шаблон найден и не был последним.
        """
        for i, tmpl in enumerate(self._templates):
            if tmpl["name"] == name and i < len(self._templates) - 1:
                self._templates[i], self._templates[i + 1] = (
                    self._templates[i + 1],
                    self._templates[i],
                )
                self._save()
                return True
        return False

    def set_order(self, ordered_names: List[str]) -> bool:
        """Устанавливает новый порядок по списку имён.

        Все существующие шаблоны должны быть в ``ordered_names``,
        иначе операция отклоняется: не позволяем случайно потерять
        шаблоны при drag&drop.

        Returns:
            ``True``, если порядок был успешно применён.
        """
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