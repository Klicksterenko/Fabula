"""CRUD для settings_prompts.json + модель лорбука."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from rpformatter.core.prompts import json_path as settings_json_path


# ---------- ЛОРБУК: ИСТОРИЯ ----------

@dataclass
class StoryNote:
    """Отдельная заметка по лору/сюжету: название + многострочный текст."""

    title: str
    body: str = ""

    def to_dict(self) -> dict:
        return {"title": self.title.strip(), "body": self.body}

    @classmethod
    def from_dict(cls, data) -> "StoryNote":
        # Совместимость: старый формат story_aspects — просто строки
        if isinstance(data, str):
            text = data.strip()
            return cls(title="", body=text)
        if not isinstance(data, dict):
            return cls(title="", body="")
        return cls(
            title=str(data.get("title", "") or "").strip(),
            body=str(data.get("body", "") or ""),
        )


# ---------- ЛОРБУК: ПЕРСОНАЖ ----------

@dataclass
class LoreCharacter:
    """Персонаж сеттинга — минимум полей для лорбука.
    Одежда/пресеты/наряд хранятся отдельно в CharactersStore и только для is_player_character=True.
    """

    first_name: str
    last_name: str = ""
    birth_date: str = ""  # ISO: "1961-03-13" или ""
    gender: str = ""  # "male" / "female" / "other" / ""
    notes: str = ""
    is_player_character: bool = False

    @property
    def full_name(self) -> str:
        parts = []
        if self.first_name.strip():
            parts.append(self.first_name.strip())
        if self.last_name.strip():
            parts.append(self.last_name.strip())
        return " ".join(parts)

    def to_dict(self) -> dict:
        return {
            "first_name": self.first_name.strip(),
            "last_name": self.last_name.strip(),
            "birth_date": self.birth_date.strip(),
            "gender": self.gender.strip(),
            "notes": self.notes,
            "is_player_character": bool(self.is_player_character),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LoreCharacter":
        return cls(
            first_name=str(data.get("first_name", "") or "").strip(),
            last_name=str(data.get("last_name", "") or "").strip(),
            birth_date=str(data.get("birth_date", "") or "").strip(),
            gender=str(data.get("gender", "") or "").strip(),
            notes=str(data.get("notes", "") or ""),
            is_player_character=bool(data.get("is_player_character", False)),
        )


# ---------- СЕТТИНГ ----------

@dataclass
class SettingEntry:
    """Один сеттинг: промпт, чат, warning, лорбук."""

    title: str
    deepseek_chat_url: str = ""
    warning_prompt: str = ""
    entry_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    lore_characters: list[LoreCharacter] = field(default_factory=list)
    story_notes: list[StoryNote] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "title": self.title.strip(),
            "deepseek_chat_url": self.deepseek_chat_url.strip(),
            "warning_prompt": self.warning_prompt,
            "lore_characters": [c.to_dict() for c in self.lore_characters],
            "story_notes": [n.to_dict() for n in self.story_notes],
        }

    @classmethod
    def from_dict(cls, data: dict, *, entry_id: str | None = None) -> "SettingEntry":
        lore_raw = data.get("lore_characters") or []
        lore = [
            LoreCharacter.from_dict(x)
            for x in lore_raw
            if isinstance(x, dict)
        ]
        notes_raw = data.get("story_notes")
        if notes_raw is None:
            # Обратная совместимость со старым форматом story_aspects: list[str]
            notes_raw = data.get("story_aspects") or []
        notes = [StoryNote.from_dict(x) for x in notes_raw]

        return cls(
            title=str(data.get("title", "")).strip(),
            deepseek_chat_url=str(data.get("deepseek_chat_url", "") or "").strip(),
            warning_prompt=str(data.get("warning_prompt", "") or ""),
            entry_id=entry_id or str(uuid.uuid4()),
            lore_characters=lore,
            story_notes=notes,
        )

    # --- вспомогательное ---

    def player_characters(self) -> list[LoreCharacter]:
        return [c for c in self.lore_characters if c.is_player_character]

    def non_player_characters(self) -> list[LoreCharacter]:
        return [c for c in self.lore_characters if not c.is_player_character]

    def find_character(self, full_name: str) -> LoreCharacter | None:
        target = (full_name or "").strip()
        if not target:
            return None
        for c in self.lore_characters:
            if c.full_name == target:
                return c
        return None

    def remove_character(self, full_name: str) -> bool:
        target = (full_name or "").strip()
        if not target:
            return False
        for i, c in enumerate(self.lore_characters):
            if c.full_name == target:
                del self.lore_characters[i]
                return True
        return False

    def compile_dump(self) -> str:
        """Собирает текстовый дамп лорбука для промпта/превью."""
        parts: list[str] = [f"# Сеттинг: {self.title}"]

        if self.story_notes:
            parts.append("## Ключевые аспекты сюжета")
            for n in self.story_notes:
                title = n.title.strip()
                body = n.body.strip()
                if not title and not body:
                    continue
                if title:
                    parts.append(f"### {title}")
                if body:
                    parts.append(body)

        pcs = self.player_characters()
        npcs = self.non_player_characters()

        if pcs:
            parts.append("## Управляемые персонажи")
            for c in pcs:
                parts.append(self._character_block(c))

        if npcs:
            parts.append("## Прочие персонажи")
            for c in npcs:
                parts.append(self._character_block(c))

        return "\n\n".join(parts)

    @staticmethod
    def _character_block(c: LoreCharacter) -> str:
        lines = [f"### {c.full_name}"]
        if c.birth_date:
            lines.append(f"Дата рождения: {c.birth_date}")
        if c.gender:
            lines.append(f"Пол: {c.gender}")
        if c.notes:
            lines.append(c.notes.strip())
        return "\n".join(lines)


# ---------- ХРАНИЛИЩЕ ----------

class SettingsPromptsStore:
    def __init__(self) -> None:
        self.default_chat_url: str = "https://chat.deepseek.com/"
        self.entries: list[SettingEntry] = []
        self._path: Path = settings_json_path()
        self.reload()

    @property
    def path(self) -> Path:
        return self._path

    def reload(self) -> None:
        self.default_chat_url = "https://chat.deepseek.com/"
        self.entries = []
        if not self._path.exists():
            return

        with open(self._path, encoding="utf-8") as handle:
            data = json.load(handle)

        if not isinstance(data, dict):
            return

        default = str(data.get("default_deepseek_chat_url", "")).strip()
        self.default_chat_url = default or self.default_chat_url

        for item in data.get("settings", []):
            if isinstance(item, dict) and item.get("title"):
                self.entries.append(SettingEntry.from_dict(item))

    # --- ГЕТТЕРЫ ---

    def get_settings_titles(self) -> list[str]:
        return [e.title for e in self.entries]

    def chat_urls_by_title(self) -> dict[str, str]:
        return {
            e.title: (e.deepseek_chat_url or self.default_chat_url)
            for e in self.entries
            if e.title
        }

    def warning_prompts_by_title(self) -> dict[str, str]:
        return {e.title: e.warning_prompt for e in self.entries if e.title}

    def find_entry_by_title(self, title: str) -> SettingEntry | None:
        target = (title or "").strip()
        if not target:
            return None
        for e in self.entries:
            if e.title == target:
                return e
        return None

    def get_player_character_names(self, title: str) -> list[str]:
        entry = self.find_entry_by_title(title)
        if entry is None:
            return []
        return [c.full_name for c in entry.player_characters() if c.full_name]

    # --- СОХРАНЕНИЕ ---

    def save(
            self,
            entries: list[SettingEntry],
            default_chat_url: str,
            *,
            renames: dict[str, str] | None = None,
    ) -> None:
        """Сохраняет JSON. renames: старый title -> новый title."""
        titles = [e.title.strip() for e in entries]
        if not titles:
            raise ValueError("Нужен хотя бы один сеттинг")
        if any(not t for t in titles):
            raise ValueError("Название сеттинга не может быть пустым")
        if len(titles) != len(set(titles)):
            raise ValueError("Названия сеттингов должны быть уникальными")

        payload = {
            "default_deepseek_chat_url": (default_chat_url or "").strip()
                                         or "https://chat.deepseek.com/",
            "settings": [e.to_dict() for e in entries],
        }

        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        tmp.replace(self._path)

        self.default_chat_url = payload["default_deepseek_chat_url"]
        self.entries = deepcopy(entries)

        if renames:
            from rpformatter.core.models.characters_store import CharactersStore
            from rpformatter.core.models.tab_drafts_store import TabDraftsStore

            chars = CharactersStore()
            for old_title, new_title in renames.items():
                if old_title and new_title and old_title != new_title:
                    chars.rename_prompt_key(old_title, new_title)
                    TabDraftsStore.rename_setting_storage(old_title, new_title)

    def detect_renames(
            self,
            before: list[SettingEntry],
            after: list[SettingEntry],
    ) -> dict[str, str]:
        old_by_id = {e.entry_id: e.title for e in before}
        renames: dict[str, str] = {}
        for entry in after:
            old_title = old_by_id.get(entry.entry_id)
            if old_title and old_title != entry.title:
                renames[old_title] = entry.title
        return renames

    def snapshot_entries(self) -> list[SettingEntry]:
        return deepcopy(self.entries)
