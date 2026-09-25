from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import QSettings, Signal, QObject

from rpformatter.core.stores.settings_store import load_json_dict
from rpformatter.core.world_time import (
    parse_birthday,
    parse_iso_date,
    split_character_name,
    age_on,
)


@dataclass
class CharactersSnapshot:
    """Read-friendly snapshot for UI panels."""

    characters: list[str]
    current_character: str


# Тип провайдера: (prompt_key, character_name) -> dict | None
LoreLookup = Callable[[str, str], Optional[dict]]


class CharactersStore(QObject):
    """
    Persistent store for:
    - characters_map: prompt_key -> list[str] (ТОЛЬКО управляемые персонажи)
    - current_character_map: prompt_key -> str
    - character_details_map: prompt_key -> {character_name: обвес (одежда)}
    - world_state_map: prompt_key -> {iso_date, location, datetime_raw}

    Метаданные (имя, дата рождения, пол) читаются из лорбука через lore_lookup.
    """

    ORG = "RPFormatter"
    APP = "App"

    character_details_updated = Signal(str, str)
    world_state_updated = Signal(str)
    # Эмитится, когда список управляемых персонажей изменился извне (лорбук)
    characters_list_updated = Signal(str)

    def __init__(
        self,
        settings: QSettings | None = None,
        lore_lookup: LoreLookup | None = None,
    ):
        super().__init__()

        self._settings = settings or QSettings(self.ORG, self.APP)
        self._lore_lookup: LoreLookup | None = lore_lookup

        self.characters_map: dict[str, list[str]] = load_json_dict(
            self._settings, "characters_map"
        )
        self.current_character_map: dict[str, str] = load_json_dict(
            self._settings, "current_character_map"
        )
        self.character_details_map: dict[str, dict[str, dict]] = load_json_dict(
            self._settings, "character_details_map"
        )
        self.world_state_map: dict[str, dict] = load_json_dict(
            self._settings, "world_state_map"
        )

    # --- ВНУТРЕННЕЕ ---

    def _ensure_prompt(self, prompt_key: str) -> None:
        if prompt_key not in self.characters_map:
            self.characters_map[prompt_key] = []

        if prompt_key not in self.current_character_map:
            chars = self.characters_map.get(prompt_key, [])
            self.current_character_map[prompt_key] = chars[0] if chars else ""

        if prompt_key not in self.character_details_map:
            self.character_details_map[prompt_key] = {}
        if prompt_key not in self.world_state_map:
            self.world_state_map[prompt_key] = {}

    def _lookup_lore(self, prompt_key: str, character_name: str) -> dict | None:
        if self._lore_lookup is None:
            return None
        try:
            return self._lore_lookup(prompt_key, character_name)
        except Exception:
            return None

    # --- СНАПШОТ ---

    def get_snapshot(self, prompt_key: str) -> CharactersSnapshot:
        self._ensure_prompt(prompt_key)
        return CharactersSnapshot(
            characters=list(self.characters_map.get(prompt_key, [])),
            current_character=str(self.current_character_map.get(prompt_key, "")),
        )

    # --- ДЕТАЛИ ПЕРСОНАЖА ---

    def get_character_details(self, prompt_key: str, character_name: str) -> dict:
        """Возвращает нормализованные детали.
        Метаданные берутся из лорбука (если доступен), обвес — из локального map.
        """
        self._ensure_prompt(prompt_key)
        raw = self.character_details_map[prompt_key].get(character_name, {})
        lore = self._lookup_lore(prompt_key, character_name)
        return self._normalize_details(character_name, raw, lore)

    @staticmethod
    def _normalize_details(
        character_name: str,
        details: dict | None,
        lore: dict | None = None,
    ) -> dict:
        data = dict(details or {})
        lore = dict(lore or {})

        # --- Имена: приоритет у лорбука, потом details, потом парсинг из полного имени ---
        first = str(lore.get("first_name", "") or data.get("first_name", "") or "").strip()
        last = str(lore.get("last_name", "") or data.get("last_name", "") or "").strip()
        if not first and not last:
            first, last = split_character_name(character_name)

        # --- Дата рождения: приоритет у лорбука ---
        birth_date = str(lore.get("birth_date", "") or data.get("birth_date", "") or "").strip()

        # --- Пол: приоритет у лорбука ---
        gender = str(lore.get("gender", "") or data.get("gender", "") or "").strip()
        if gender not in {"male", "female", "other"}:
            gender = ""

        gender_custom = str(data.get("gender_custom", "") or "").strip()
        # Если из лорбука пришёл "other", а custom-строки нет — берём из details (на случай старых данных)
        if gender == "other" and not gender_custom:
            gender_custom = str(lore.get("gender_custom", "") or "").strip()

        # --- Заметки: только из лорбука ---
        notes = str(lore.get("notes", "") or "").strip()

        return {
            "first_name": first,
            "last_name": last,
            "birth_date": birth_date,
            "gender": gender,
            "gender_custom": gender_custom,
            "notes": notes,
            "is_player_character": bool(lore.get("is_player_character", True)),
            "clothing_items": data.get("clothing_items", []) or [],
            "clothing_presets": data.get("clothing_presets", {}) or [],
            "current_outfit": data.get("current_outfit", []) or [],
        }

    def update_character_details(
        self,
        prompt_key: str,
        character_name: str,
        details: dict,
    ) -> None:
        """Сохраняет обвес. Метаданные (имя/дата/пол) в map не пишутся —
        они читаются из лорбука. Всё, что пришло лишнего, отбрасываем."""
        self._ensure_prompt(prompt_key)

        clean = {
            "clothing_items": details.get("clothing_items", []) or [],
            "clothing_presets": details.get("clothing_presets", {}) or [],
            "current_outfit": details.get("current_outfit", []) or [],
        }
        self.character_details_map[prompt_key][character_name] = clean

        self.save()
        self.character_details_updated.emit(prompt_key, character_name)

    # --- WORLD STATE ---

    def get_world_state(self, prompt_key: str) -> dict:
        self._ensure_prompt(prompt_key)
        state = self.world_state_map.get(prompt_key, {})
        return {
            "iso_date": str(state.get("iso_date", "") or ""),
            "location": str(state.get("location", "") or ""),
            "datetime_raw": str(state.get("datetime_raw", "") or ""),
        }

    def update_world_state(
        self,
        prompt_key: str,
        *,
        iso_date: str = "",
        location: str = "",
        datetime_raw: str = "",
    ) -> bool:
        self._ensure_prompt(prompt_key)
        current = self.get_world_state(prompt_key)
        next_state = {
            "iso_date": (iso_date or "").strip(),
            "location": (location or "").strip(),
            "datetime_raw": (datetime_raw or "").strip(),
        }
        if current == next_state:
            return False
        self.world_state_map[prompt_key] = next_state
        self.save()
        self.world_state_updated.emit(prompt_key)
        return True

    # --- ЯРЛЫКИ / ВОЗРАСТ ---

    @staticmethod
    def gender_label(details: dict) -> str:
        gender = details.get("gender", "")
        if gender == "male":
            return "Мужской"
        if gender == "female":
            return "Женский"
        custom = str(details.get("gender_custom", "") or "").strip()
        if gender == "other" and custom:
            return custom
        if gender == "other":
            return "Другой"
        return ""

    def display_age(self, prompt_key: str, character_name: str) -> int | None:
        details = self.get_character_details(prompt_key, character_name)
        birth = parse_birthday(details.get("birth_date", ""))
        world = parse_iso_date(self.get_world_state(prompt_key).get("iso_date", ""))
        if birth is None or world is None:
            return None
        return age_on(birth, world)

    # --- СПИСОК ПК ---

    def set_current_character(self, prompt_key: str, name: str) -> None:
        self._ensure_prompt(prompt_key)
        self.current_character_map[prompt_key] = name or ""
        self.save()

    def sync_player_characters(self, prompt_key: str, names: list[str]) -> None:
        """Устанавливает список управляемых персонажей из лорбука.
        Обвес в character_details_map сохраняется даже для тех, кого убрали из списка,
        чтобы при возврате флага 'Управляемый' вернуть одежду.
        """
        self._ensure_prompt(prompt_key)

        cleaned = [n.strip() for n in names if n and n.strip()]
        # Уникальность с сохранением порядка
        seen = set()
        unique: list[str] = []
        for n in cleaned:
            if n not in seen:
                seen.add(n)
                unique.append(n)

        old_list = list(self.characters_map.get(prompt_key, []))
        if old_list == unique:
            return

        self.characters_map[prompt_key] = unique

        current = self.current_character_map.get(prompt_key)
        if current not in unique:
            self.current_character_map[prompt_key] = unique[0] if unique else ""

        self.save()
        self.characters_list_updated.emit(prompt_key)

    # --- СТАРЫЕ МЕТОДЫ (совместимость) ---

    def add_character(self, prompt_key: str, name: str) -> None:
        """Больше не используется UI, но оставим для совместимости."""
        self._ensure_prompt(prompt_key)
        name = (name or "").strip()
        if not name or name in self.characters_map[prompt_key]:
            return
        self.characters_map[prompt_key].append(name)
        self.current_character_map[prompt_key] = name
        self.save()
        self.characters_list_updated.emit(prompt_key)

    def rename_character(self, prompt_key: str, old_name: str, new_name: str) -> None:
        self._ensure_prompt(prompt_key)
        old_name = (old_name or "").strip()
        new_name = (new_name or "").strip()
        if not old_name or not new_name or old_name == new_name:
            return

        chars = self.characters_map[prompt_key]
        if old_name not in chars or new_name in chars:
            return

        idx = chars.index(old_name)
        chars[idx] = new_name

        if old_name in self.character_details_map[prompt_key]:
            self.character_details_map[prompt_key][new_name] = self.character_details_map[prompt_key].pop(old_name)

        if self.current_character_map.get(prompt_key) == old_name:
            self.current_character_map[prompt_key] = new_name

        self.save()
        self.characters_list_updated.emit(prompt_key)

    def reorder_characters(self, prompt_key: str, ordered_names: list[str]) -> None:
        if prompt_key not in self.characters_map:
            return
        current = self.characters_map[prompt_key]
        if set(ordered_names) != set(current):
            return
        self.characters_map[prompt_key] = ordered_names
        self.save()

    def delete_character(self, prompt_key: str, name: str) -> None:
        self._ensure_prompt(prompt_key)
        name = (name or "").strip()
        chars = self.characters_map[prompt_key]
        if not chars or name not in chars:
            return

        chars[:] = [c for c in chars if c != name]
        if self.current_character_map.get(prompt_key) == name:
            self.current_character_map[prompt_key] = chars[0] if chars else ""

        self.character_details_map[prompt_key].pop(name, None)
        self.save()
        self.characters_list_updated.emit(prompt_key)

    def rename_prompt_key(self, old_key: str, new_key: str) -> None:
        old_key = (old_key or "").strip()
        new_key = (new_key or "").strip()
        if not old_key or not new_key or old_key == new_key:
            return
        if old_key not in self.characters_map:
            return
        if new_key in self.characters_map:
            return

        self.characters_map[new_key] = self.characters_map.pop(old_key)
        if old_key in self.current_character_map:
            self.current_character_map[new_key] = self.current_character_map.pop(old_key)
        if old_key in self.character_details_map:
            self.character_details_map[new_key] = self.character_details_map.pop(old_key)
        if old_key in self.world_state_map:
            self.world_state_map[new_key] = self.world_state_map.pop(old_key)
        self.save()

    def refresh_current_if_missing(self, prompt_key: str) -> str:
        snap = self.get_snapshot(prompt_key)
        if snap.current_character and snap.current_character in snap.characters:
            return snap.current_character
        if snap.characters:
            self.current_character_map[prompt_key] = snap.characters[0]
        else:
            self.current_character_map[prompt_key] = ""
        self.save()
        return self.current_character_map[prompt_key]

    # --- СОХРАНЕНИЕ ---

    def save(self) -> None:
        import json

        self._settings.setValue(
            "characters_map",
            json.dumps(self.characters_map, ensure_ascii=False),
        )
        self._settings.setValue(
            "current_character_map",
            json.dumps(self.current_character_map, ensure_ascii=False),
        )
        self._settings.setValue(
            "character_details_map",
            json.dumps(self.character_details_map, ensure_ascii=False),
        )
        self._settings.setValue(
            "world_state_map",
            json.dumps(self.world_state_map, ensure_ascii=False),
        )