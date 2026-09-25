from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

from rpformatter.core.stores.settings_store import load_json_dict


@dataclass
class TabDraft:
    tab_id: str
    title: str
    text: str
    is_closed: bool
    updated_at: int
    is_pinned: bool


class TabDraftsStore:
    ORG = "RPFormatter"
    APP = "App"
    EDITOR_TAB_ID = "__editor__"
    EDITOR_TITLE = "Редактор"
    STORAGE_VERSION = 1

    def __init__(self, settings: QSettings | None = None, setting_id: str | None = None):
        self._settings = settings or QSettings(self.ORG, self.APP)
        self._setting_id = setting_id

        # Формируем ключи в зависимости от наличия setting_id
        self._key_tabs_map = f"tabs_map_{setting_id}"
        self._key_open_tab_ids = f"open_tab_ids_{setting_id}"
        self._key_current_tab_id = f"current_tab_id_{setting_id}"

        self._storage_path = self._resolve_storage_path()
        loaded = self._load_from_file()
        if loaded is None:
            loaded = self._load_from_settings()
            if self._has_settings_payload(loaded):
                self._backup_registry_payload(loaded)
            self.tabs_map = loaded["tabs_map"]
            self.open_tab_ids = loaded["open_tab_ids"]
            self.current_tab_id = loaded["current_tab_id"]
            self._normalize()
            # Миграция в файловое хранилище при первом запуске.
            self._save_to_file()
            return

        self.tabs_map = loaded["tabs_map"]
        self.open_tab_ids = loaded["open_tab_ids"]
        self.current_tab_id = loaded["current_tab_id"]
        self._normalize()

    def _resolve_storage_path(self) -> Path:
        base_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        if not base_dir:
            base_dir = str(Path.home() / ".rpformatter")
        base_path = Path(base_dir)
        base_path.mkdir(parents=True, exist_ok=True)

        if self._setting_id:
            filename = f"tab_drafts_{self._setting_id}.json"
        else:
            filename = "tab_drafts.json"
        return base_path / filename

    def _load_from_settings(self) -> dict[str, object]:
        return {
            "tabs_map": load_json_dict(self._settings, self._key_tabs_map),
            "open_tab_ids": self._load_list(self._key_open_tab_ids),
            "current_tab_id": str(self._settings.value(self._key_current_tab_id, "") or ""),
        }

    @staticmethod
    def _has_settings_payload(payload: dict[str, object]) -> bool:
        tabs_map = payload.get("tabs_map")
        open_tab_ids = payload.get("open_tab_ids")
        current_tab_id = str(payload.get("current_tab_id", "") or "")
        return bool(tabs_map or open_tab_ids or current_tab_id)

    def _load_from_file(self) -> dict[str, object] | None:
        if not self._storage_path.exists():
            return None
        try:
            raw = self._storage_path.read_text(encoding="utf-8")
            parsed = json.loads(raw)
        except (OSError, json.JSONDecodeError):
            return None

        if not isinstance(parsed, dict):
            return None
        version = parsed.get("version")
        if version not in (None, self.STORAGE_VERSION):
            return None
        tabs_map = parsed.get("tabs_map")
        open_tab_ids = parsed.get("open_tab_ids")
        current_tab_id = parsed.get("current_tab_id", "")
        if not isinstance(tabs_map, dict):
            tabs_map = {}
        if not isinstance(open_tab_ids, list):
            open_tab_ids = []
        return {
            "tabs_map": tabs_map,
            "open_tab_ids": [str(x) for x in open_tab_ids if str(x)],
            "current_tab_id": str(current_tab_id or ""),
        }

    def _save_to_file(self) -> None:
        payload = {
            "version": self.STORAGE_VERSION,
            "tabs_map": self.tabs_map,
            "open_tab_ids": self.open_tab_ids,
            "current_tab_id": self.current_tab_id,
        }
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self._storage_path.with_suffix(f"{self._storage_path.suffix}.tmp")
        data = json.dumps(payload, ensure_ascii=False)
        temp_path.write_text(data, encoding="utf-8")
        os.replace(temp_path, self._storage_path)

    def _backup_registry_payload(self, payload: dict[str, object]) -> None:
        backup = {
            "source": "QSettings/WindowsRegistry",
            "setting_id": self._setting_id or "",
            "keys": {
                "tabs_map": self._key_tabs_map,
                "open_tab_ids": self._key_open_tab_ids,
                "current_tab_id": self._key_current_tab_id,
            },
            "data": payload,
            "migrated_at": self._now(),
        }
        backup_name = (
            f"tab_drafts_registry_backup_{self._setting_id}.json"
            if self._setting_id
            else "tab_drafts_registry_backup.json"
        )
        backup_path = self._storage_path.parent / backup_name
        temp_path = backup_path.with_suffix(f"{backup_path.suffix}.tmp")
        data = json.dumps(backup, ensure_ascii=False)
        temp_path.write_text(data, encoding="utf-8")
        os.replace(temp_path, backup_path)

    @classmethod
    def migrate_from_registry(cls, setting_id: str | None = None, settings: QSettings | None = None) -> bool:
        """
        Принудительно переносит заметки из QSettings в JSON-файл для указанного setting_id.
        Возвращает True, если найдено и перенесено содержимое из реестра.
        """
        store = cls(settings=settings, setting_id=setting_id)
        registry_payload = store._load_from_settings()
        if not store._has_settings_payload(registry_payload):
            return False
        if not store._storage_path.exists():
            return True
        # Если файл уже есть и в реестре тоже есть данные, не затираем файл.
        # Сохраняем только резервную копию реестра.
        store._backup_registry_payload(registry_payload)
        return True

    @classmethod
    def rename_setting_storage(cls, old_id: str, new_id: str, settings: QSettings | None = None) -> None:
        """Переименовывает файл заметок и ключи QSettings при смене title сеттинга."""
        old_id = (old_id or "").strip()
        new_id = (new_id or "").strip()
        if not old_id or not new_id or old_id == new_id:
            return

        qsettings = settings or QSettings(cls.ORG, cls.APP)
        old_store = cls(settings=qsettings, setting_id=old_id)
        new_path = old_store._storage_path.parent / f"tab_drafts_{new_id}.json"

        if old_store._storage_path.exists() and not new_path.exists():
            old_store._storage_path.rename(new_path)

        for suffix in ("tabs_map", "open_tab_ids", "current_tab_id"):
            old_key = f"{suffix}_{old_id}"
            new_key = f"{suffix}_{new_id}"
            if qsettings.contains(old_key) and not qsettings.contains(new_key):
                qsettings.setValue(new_key, qsettings.value(old_key))
            qsettings.remove(old_key)

    def _load_list(self, key: str) -> list[str]:
        raw = self._settings.value(key)
        if isinstance(raw, list):
            return [str(x) for x in raw if str(x)]
        if isinstance(raw, str):
            try:
                data = json.loads(raw)
                if isinstance(data, list):
                    return [str(x) for x in data if str(x)]
            except json.JSONDecodeError:
                return []
        return []

    @staticmethod
    def _now() -> int:
        return int(time.time())

    @staticmethod
    def _new_id() -> str:
        return uuid.uuid4().hex

    def _tab_or_none(self, tab_id: str) -> TabDraft | None:
        data = self.tabs_map.get(tab_id)
        if not isinstance(data, dict):
            return None
        return TabDraft(
            tab_id=tab_id,
            title=str(data.get("title", "") or ""),
            text=str(data.get("text", "") or ""),
            is_closed=bool(data.get("is_closed", False)),
            updated_at=int(data.get("updated_at", 0) or 0),
            is_pinned=bool(data.get("is_pinned", False)),
        )

    def _ensure_title(self, title: str) -> str:
        title = (title or "").strip()
        return title or self.next_default_title()

    def _normalize(self) -> None:
        fixed: dict[str, dict] = {}
        for tab_id, raw in self.tabs_map.items():
            if not isinstance(tab_id, str) or not isinstance(raw, dict):
                continue
            fixed[tab_id] = {
                "title": str(raw.get("title", "") or ""),
                "text": str(raw.get("text", "") or ""),
                "is_closed": bool(raw.get("is_closed", False)),
                "updated_at": int(raw.get("updated_at", 0) or 0),
                "is_pinned": bool(raw.get("is_pinned", False)),
            }
        self.tabs_map = fixed
        self._ensure_editor_tab()
        self.open_tab_ids = [tid for tid in self.open_tab_ids if tid in self.tabs_map]
        for tab_id in self.open_tab_ids:
            self.tabs_map[tab_id]["is_closed"] = False
        if self.EDITOR_TAB_ID not in self.open_tab_ids:
            self.open_tab_ids.insert(0, self.EDITOR_TAB_ID)
        self.tabs_map[self.EDITOR_TAB_ID]["is_closed"] = False
        self.tabs_map[self.EDITOR_TAB_ID]["is_pinned"] = True
        self.tabs_map[self.EDITOR_TAB_ID]["title"] = self.EDITOR_TITLE
        if self.current_tab_id not in self.open_tab_ids:
            self.current_tab_id = self.open_tab_ids[0] if self.open_tab_ids else ""

    def _ensure_editor_tab(self) -> None:
        current = self.tabs_map.get(self.EDITOR_TAB_ID)
        if not isinstance(current, dict):
            self.tabs_map[self.EDITOR_TAB_ID] = {
                "title": self.EDITOR_TITLE,
                "text": "",
                "is_closed": False,
                "updated_at": self._now(),
                "is_pinned": True,
            }
            return
        current["title"] = self.EDITOR_TITLE
        current["is_pinned"] = True
        current["is_closed"] = False

    def next_default_title(self) -> str:
        used = {str(v.get("title", "")) for v in self.tabs_map.values()}
        n = 1
        while True:
            title = f"Заметка {n}"
            if title not in used:
                return title
            n += 1

    def create_tab(self, title: str = "", text: str = "") -> str:
        tab_id = self._new_id()
        self.tabs_map[tab_id] = {
            "title": self._ensure_title(title),
            "text": text or "",
            "is_closed": False,
            "updated_at": self._now(),
            "is_pinned": False,
        }
        self.open_tab_ids.append(tab_id)
        self.current_tab_id = tab_id
        self.save()
        return tab_id

    def close_tab(self, tab_id: str) -> None:
        if tab_id == self.EDITOR_TAB_ID:
            return
        if tab_id not in self.tabs_map:
            return
        self.tabs_map[tab_id]["is_closed"] = True
        self.open_tab_ids = [tid for tid in self.open_tab_ids if tid != tab_id]
        if self.current_tab_id == tab_id:
            self.current_tab_id = self.open_tab_ids[-1] if self.open_tab_ids else ""
        self.save()

    def open_tab(self, tab_id: str) -> bool:
        if tab_id not in self.tabs_map:
            return False
        if tab_id not in self.open_tab_ids:
            self.open_tab_ids.append(tab_id)
        self.tabs_map[tab_id]["is_closed"] = False
        self.current_tab_id = tab_id
        self.save()
        return True

    def rename_tab(self, tab_id: str, title: str) -> None:
        if tab_id not in self.tabs_map:
            return
        if tab_id == self.EDITOR_TAB_ID:
            self.tabs_map[tab_id]["title"] = self.EDITOR_TITLE
            self.save()
            return
        self.tabs_map[tab_id]["title"] = self._ensure_title(title)
        self.tabs_map[tab_id]["updated_at"] = self._now()
        self.save()

    def update_text(self, tab_id: str, text: str) -> None:
        if tab_id not in self.tabs_map:
            return
        self.tabs_map[tab_id]["text"] = text or ""
        self.tabs_map[tab_id]["updated_at"] = self._now()
        self.save()

    def set_current_tab(self, tab_id: str) -> None:
        if tab_id in self.open_tab_ids:
            self.current_tab_id = tab_id
            self.save()

    def get_tab(self, tab_id: str) -> TabDraft | None:
        return self._tab_or_none(tab_id)

    def list_open(self) -> list[TabDraft]:
        items: list[TabDraft] = []
        for tid in self.open_tab_ids:
            tab = self._tab_or_none(tid)
            if tab:
                items.append(tab)
        return items

    def list_closed(self) -> list[TabDraft]:
        items = []
        for tab_id, data in self.tabs_map.items():
            if bool(data.get("is_closed", False)) and tab_id != self.EDITOR_TAB_ID:
                tab = self._tab_or_none(tab_id)
                if tab:
                    items.append(tab)
        items.sort(key=lambda x: x.updated_at, reverse=True)
        return items

    def list_notes(self) -> list[TabDraft]:
        items = []
        for tab_id, _ in self.tabs_map.items():
            if tab_id == self.EDITOR_TAB_ID:
                continue
            tab = self._tab_or_none(tab_id)
            if tab:
                items.append(tab)
        items.sort(key=lambda x: x.updated_at, reverse=True)
        return items

    def delete_tab_permanently(self, tab_id: str) -> bool:
        if not tab_id or tab_id == self.EDITOR_TAB_ID:
            return False
        if tab_id not in self.tabs_map:
            return False
        self.tabs_map.pop(tab_id, None)
        self.open_tab_ids = [tid for tid in self.open_tab_ids if tid != tab_id]
        if self.current_tab_id == tab_id:
            self.current_tab_id = self.EDITOR_TAB_ID
        self.save()
        return True

    def search_closed(self, query: str) -> list[TabDraft]:
        q = (query or "").strip().lower()
        items = self.list_closed()
        if not q:
            return items
        return [x for x in items if q in x.title.lower() or q in x.text.lower()]

    def ensure_initial_tab(self) -> str:
        self._ensure_editor_tab()
        if self.EDITOR_TAB_ID not in self.open_tab_ids:
            self.open_tab_ids.insert(0, self.EDITOR_TAB_ID)
        if self.current_tab_id not in self.open_tab_ids:
            self.current_tab_id = self.EDITOR_TAB_ID
        self.save()
        return self.current_tab_id

    def migrate_legacy_draft(self, draft_text: str) -> None:
        if len(self.tabs_map) > 1:
            return
        text = (draft_text or "").strip()
        if not text:
            return
        self.update_text(self.EDITOR_TAB_ID, text)

    def save(self) -> None:
        self._save_to_file()
