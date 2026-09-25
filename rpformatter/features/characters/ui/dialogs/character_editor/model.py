from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from rpformatter.core.stores.characters_store import CharactersStore


class CharacterEditorModel(QObject):
    """Состояние редактора персонажа: гардероб, пресеты, текущий наряд.

    Ничего не знает о виджетах; об изменениях сообщает сигналами.
    """

    wardrobe_changed = Signal()
    presets_changed = Signal()
    outfit_changed = Signal()

    def __init__(
        self,
        store: CharactersStore,
        prompt_key: str,
        character_name: str,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._prompt_key = prompt_key
        self._character_name = character_name
        self._details: dict = {}
        self._load()

    # ------------------------------ load / save

    def _load(self) -> None:
        details = self._store.get_character_details(self._prompt_key, self._character_name)
        self._details = details.copy()
        self._details.setdefault("clothing_items", [])
        self._details.setdefault("clothing_presets", {})
        self._details.setdefault("current_outfit", [])

    def save(self) -> None:
        self._store.update_character_details(
            self._prompt_key,
            self._character_name,
            {
                "clothing_items": self._details["clothing_items"],
                "clothing_presets": self._details["clothing_presets"],
                "current_outfit": self._details["current_outfit"],
            },
        )

    # ------------------------------ getters

    @property
    def clothing_items(self) -> list[dict]:
        return self._details["clothing_items"]

    @property
    def presets(self) -> dict[str, list[dict]]:
        return self._details["clothing_presets"]

    @property
    def outfit(self) -> list[dict]:
        return self._details["current_outfit"]

    def item_at(self, row: int) -> dict | None:
        items = self._details["clothing_items"]
        return items[row] if 0 <= row < len(items) else None

    def preset_items(self, name: str) -> list[dict]:
        return self._details["clothing_presets"].get(name, [])

    # ------------------------------ wardrobe

    def add_clothing_item(self, item: dict) -> bool:
        name = item.get("name", "").strip()
        if not name or any(it.get("name") == name for it in self.clothing_items):
            return False
        self.clothing_items.append(item)
        self.wardrobe_changed.emit()
        return True

    def update_clothing_item(self, row: int, new_item: dict) -> bool:
        old_item = self.item_at(row)
        if old_item is None:
            return False
        new_name = new_item.get("name", "").strip()
        if not new_name:
            return False
        old_name = old_item.get("name", "")
        if new_name != old_name and any(
            it.get("name") == new_name for it in self.clothing_items if it is not old_item
        ):
            return False

        self.clothing_items[row] = new_item

        for preset_items in self.presets.values():
            for it in preset_items:
                if it.get("name") == old_name:
                    it.update(new_item)
        for it in self.outfit:
            if it.get("name") == old_name:
                it.update(new_item)

        self.wardrobe_changed.emit()
        self.presets_changed.emit()
        self.outfit_changed.emit()
        return True

    def delete_clothing_item(self, row: int) -> None:
        item = self.item_at(row)
        if item is None:
            return
        name = item.get("name", "")
        del self.clothing_items[row]

        for preset_items in self.presets.values():
            preset_items[:] = [it for it in preset_items if it.get("name") != name]
        self.outfit[:] = [it for it in self.outfit if it.get("name") != name]

        self.wardrobe_changed.emit()
        self.presets_changed.emit()
        self.outfit_changed.emit()

    # ------------------------------ presets

    def add_preset(self, name: str) -> bool:
        name = name.strip()
        if not name or name in self.presets:
            return False
        self.presets[name] = []
        self.presets_changed.emit()
        return True

    def delete_preset(self, name: str) -> None:
        if name in self.presets:
            del self.presets[name]
            self.presets_changed.emit()

    def add_item_to_preset(self, preset_name: str, wardrobe_row: int) -> bool:
        if preset_name not in self.presets:
            return False
        item = self.item_at(wardrobe_row)
        if item is None:
            return False
        self.presets[preset_name].append(dict(item))
        self.presets_changed.emit()
        return True

    def remove_item_from_preset(self, preset_name: str, index: int) -> None:
        items = self.presets.get(preset_name)
        if not items or not (0 <= index < len(items)):
            return
        del items[index]
        self.presets_changed.emit()

    def apply_preset_to_outfit(self, preset_name: str) -> bool:
        if preset_name not in self.presets:
            return False
        self._details["current_outfit"] = [dict(x) for x in self.presets[preset_name]]
        self.outfit_changed.emit()
        return True

    # ------------------------------ outfit

    def add_item_to_outfit(self, wardrobe_row: int) -> bool:
        item = self.item_at(wardrobe_row)
        if item is None:
            return False
        self.outfit.append(dict(item))
        self.outfit_changed.emit()
        return True

    def remove_item_from_outfit(self, index: int) -> None:
        if 0 <= index < len(self.outfit):
            del self.outfit[index]
            self.outfit_changed.emit()

    def clear_outfit(self) -> None:
        self.outfit.clear()
        self.outfit_changed.emit()