"""CRUD для settings_prompts.json."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from rpformatter.core.prompts import json_path as settings_json_path


@dataclass
class SettingEntry:
    """Один сеттинг (промпт + чат + предупреждение)."""

    title: str
    deepseek_chat_url: str = ""
    warning_prompt: str = ""
    entry_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict:
        return {
            "title": self.title.strip(),
            "deepseek_chat_url": self.deepseek_chat_url.strip(),
            "warning_prompt": self.warning_prompt,
        }

    @classmethod
    def from_dict(cls, data: dict, *, entry_id: str | None = None) -> SettingEntry:
        return cls(
            title=str(data.get("title", "")).strip(),
            deepseek_chat_url=str(data.get("deepseek_chat_url", "") or "").strip(),
            warning_prompt=str(data.get("warning_prompt", "") or ""),
            entry_id=entry_id or str(uuid.uuid4()),
        )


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
