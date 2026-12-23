"""Модель и CRUD для ``settings_prompts.json``.

Модуль содержит:

- Три dataclass-модели: :class:`StoryNote`, :class:`LoreCharacter`,
  :class:`SettingEntry` — они описывают структуру одного сеттинга.
- :class:`SettingsPromptsStore` — загрузка и атомарное сохранение
  JSON-файла.

Файл ``settings_prompts.json`` лежит в ``public/`` при разработке и рядом
с ``.exe`` в собранном приложении. Путь определяется через
:func:`rpformatter.core.prompts.json_path`.
"""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from rpformatter.core.paths import settings_json_path


# ============================================================================
# Модели лорбука
# ============================================================================


@dataclass
class StoryNote:
    """Сюжетная заметка: название + многострочный текст.

    Используется для описания заклинаний, артефактов, мест, фракций
    и любого другого лора, не привязанного к конкретному персонажу.
    """

    title: str
    body: str = ""

    def to_dict(self) -> dict:
        """Сериализует в словарь для JSON. Обрезает пробелы в названии."""
        return {"title": self.title.strip(), "body": self.body}

    @classmethod
    def from_dict(cls, data) -> "StoryNote":
        """Восстанавливает заметку из JSON-словаря.

        Поддерживает устаревший формат, где заметка была просто строкой
        (старое поле ``story_aspects``): в этом случае вся строка
        становится ``body``, а ``title`` остаётся пустым.
        """
        if isinstance(data, str):
            text = data.strip()
            return cls(title="", body=text)
        if not isinstance(data, dict):
            return cls(title="", body="")
        return cls(
            title=str(data.get("title", "") or "").strip(),
            body=str(data.get("body", "") or ""),
        )


@dataclass
class LoreCharacter:
    """Персонаж сеттинга: минимум полей для лорбука.

    Здесь только метаданные. Одежда, пресеты и текущий наряд хранятся
    отдельно, в :class:`~rpformatter.core.stores.CharactersStore`, и только
    для персонажей с ``is_player_character=True``.
    """

    first_name: str
    last_name: str = ""
    birth_date: str = ""
    """ISO-дата ``ГГГГ-ММ-ДД`` или пустая строка."""

    gender: str = ""
    """Одно из ``"male"``, ``"female"``, ``"other"`` или пустая строка."""

    notes: str = ""
    is_player_character: bool = False
    avatar_url: str = ""
    aliases: list[str] = field(default_factory=list)
    """Дополнительные варианты имени (прозвища, сокращения, клички), по которым персонаж должен находиться в URL и промптах. Пустые строки не хранятся; сравнение — по точному совпадению."""

    @property
    def full_name(self) -> str:
        """Полное имя: имя и фамилия через пробел, без лишних пробелов."""
        parts = []
        if self.first_name.strip():
            parts.append(self.first_name.strip())
        if self.last_name.strip():
            parts.append(self.last_name.strip())
        return " ".join(parts)

    def all_names(self) -> list[str]:
        """Все варианты имени персонажа: полное имя и псевдонимы.

        Полное имя идёт первым, затем псевдонимы в порядке ввода.
        Пустые строки и дубликаты отбрасываются.
        """
        seen: set[str] = set()
        result: list[str] = []
        full = self.full_name
        if full:
            seen.add(full)
            result.append(full)
        for alias in self.aliases:
            value = (alias or "").strip()
            if value and value not in seen:
                seen.add(value)
                result.append(value)
        return result

    def matches(self, name: str) -> bool:
        """Совпадает ли ``name`` с полным именем или любым псевдонимом."""
        target = (name or "").strip()
        if not target:
            return False
        return target in self.all_names()

    def to_dict(self) -> dict:
        """Сериализует в словарь для JSON."""
        return {
            "first_name": self.first_name.strip(),
            "last_name": self.last_name.strip(),
            "birth_date": self.birth_date.strip(),
            "gender": self.gender.strip(),
            "notes": self.notes,
            "is_player_character": bool(self.is_player_character),
            "avatar_url": self.avatar_url,
            "aliases": [a.strip() for a in self.aliases if a and a.strip()],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LoreCharacter":
        """Восстанавливает персонажа из JSON-словаря.

        Отсутствующие поля заполняются пустыми значениями. Строковые
        поля обрезаются по краям. ``aliases`` может отсутствовать —
        тогда список пустой (обратная совместимость).
        """
        raw_aliases = data.get("aliases") or []
        if isinstance(raw_aliases, str):
            raw_aliases = [raw_aliases]
        if not isinstance(raw_aliases, (list, tuple)):
            raw_aliases = []
        aliases: list[str] = []
        for item in raw_aliases:
            text = str(item).strip() if item is not None else ""
            if text:
                aliases.append(text)

        return cls(
            first_name=str(data.get("first_name", "") or "").strip(),
            last_name=str(data.get("last_name", "") or "").strip(),
            birth_date=str(data.get("birth_date", "") or "").strip(),
            gender=str(data.get("gender", "") or "").strip(),
            notes=str(data.get("notes", "") or ""),
            is_player_character=bool(data.get("is_player_character", False)),
            avatar_url=data.get("avatar_url", ""),
            aliases=aliases,
        )


# ============================================================================
# Модель сеттинга
# ============================================================================


@dataclass
class SettingEntry:
    """Один сеттинг: чат DeepSeek, warning, лорбук, сюжетные заметки.

    ``entry_id`` — стабильный идентификатор (UUID4). Он не меняется при
    переименовании и нужен для :meth:`SettingsPromptsStore.detect_renames`.
    """

    title: str
    deepseek_chat_url: str = ""
    google_ai_chat_url: str = ""
    warning_prompt: str = ""
    entry_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    lore_characters: list[LoreCharacter] = field(default_factory=list)
    story_notes: list[StoryNote] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Сериализует в словарь. ``entry_id`` не сохраняется в файл —
        он генерируется заново при каждой загрузке."""
        return {
            "title": self.title.strip(),
            "deepseek_chat_url": self.deepseek_chat_url.strip(),
            "google_ai_chat_url": self.google_ai_chat_url.strip(),
            "warning_prompt": self.warning_prompt,
            "lore_characters": [c.to_dict() for c in self.lore_characters],
            "story_notes": [n.to_dict() for n in self.story_notes],
        }

    @classmethod
    def from_dict(cls, data: dict, *, entry_id: str | None = None) -> "SettingEntry":
        """Восстанавливает сеттинг из JSON-словаря.

        Поддерживает миграцию старого формата: поле ``story_aspects``
        (список строк) читается как ``story_notes``.

        Args:
            data: Словарь из JSON.
            entry_id: Опциональный UUID. Если не передан — генерируется
                новый. Используется при сохранении, чтобы сохранить
                стабильность идентификатора для текущей сессии.
        """
        lore_raw = data.get("lore_characters") or []
        lore = [LoreCharacter.from_dict(x) for x in lore_raw if isinstance(x, dict)]

        notes_raw = data.get("story_notes")
        if notes_raw is None:
            notes_raw = data.get("story_aspects") or []
        notes = [StoryNote.from_dict(x) for x in notes_raw]

        return cls(
            title=str(data.get("title", "")).strip(),
            deepseek_chat_url=str(data.get("deepseek_chat_url", "") or "").strip(),
            google_ai_chat_url=str(data.get("google_ai_chat_url", "") or "").strip(),
            warning_prompt=str(data.get("warning_prompt", "") or ""),
            entry_id=entry_id or str(uuid.uuid4()),
            lore_characters=lore,
            story_notes=notes,
        )

    # ----------------------------------------------------------------
    # Помощники
    # ----------------------------------------------------------------

    def player_characters(self) -> list[LoreCharacter]:
        """Список управляемых персонажей (``is_player_character=True``)."""
        return [c for c in self.lore_characters if c.is_player_character]

    def non_player_characters(self) -> list[LoreCharacter]:
        """Список неуправляемых персонажей."""
        return [c for c in self.lore_characters if not c.is_player_character]

    def find_character(self, full_name: str) -> LoreCharacter | None:
        """Ищет персонажа по полному имени или псевдониму.

        Сначала проверяется точное совпадение с ``full_name``, затем —
        с любым из ``aliases`` персонажа. Пустая строка игнорируется.
        """
        target = (full_name or "").strip()
        if not target:
            return None
        for c in self.lore_characters:
            if c.matches(target):
                return c
        return None

    def remove_character(self, full_name: str) -> bool:
        """Удаляет персонажа по полному имени или псевдониму.

        Returns:
            ``True``, если персонаж был найден и удалён.
        """
        target = (full_name or "").strip()
        if not target:
            return False
        for i, c in enumerate(self.lore_characters):
            if c.matches(target):
                del self.lore_characters[i]
                return True
        return False

    def compile_dump(self) -> str:
        """Собирает текстовый дамп сеттинга для промпта.

        Формат — Markdown: заголовок сеттинга, секция заметок, секция
        управляемых персонажей, секция прочих персонажей. Разделитель —
        пустая строка. Порядок персонажей сохраняется как в лорбуке.

        Используется в кнопке «Превью» в настройках и как основа для
        промпта, который отправляется в DeepSeek.
        """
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
        """Формирует блок одного персонажа для :meth:`compile_dump`.

        Пропускает пустые поля: если у персонажа только имя и фамилия —
        блок состоит из одной строки ``### <Имя>``.
        """
        lines = [f"### {c.full_name}"]
        if c.birth_date:
            lines.append(f"Дата рождения: {c.birth_date}")
        if c.gender:
            lines.append(f"Пол: {c.gender}")
        if c.notes:
            lines.append(c.notes.strip())
        return "\n".join(lines)


# ============================================================================
# Хранилище
# ============================================================================


class SettingsPromptsStore:
    """Чтение и запись ``settings_prompts.json``.

    Стор держит список сеттингов в памяти и синхронизирует его с файлом
    при :meth:`reload` и :meth:`save`. Публичные геттеры возвращают копии
    или агрегаты, чтобы внешний код не мутировал внутреннее состояние.

    Запись атомарная: сначала пишется временный файл, потом он
    переименовывается поверх старого. Это защищает от повреждения JSON
    при падении во время записи.
    """

    def __init__(self) -> None:
        self.default_chat_url: str = "https://chat.deepseek.com/"
        """URL чата в DeepSeek по умолчанию для сеттингов без своего адреса."""

        self.default_google_ai_url: str = "https://google.com/ai"
        """URL чата в Google AI по умолчанию для сеттингов без своего адреса."""

        self.entries: list[SettingEntry] = []
        """Загруженные сеттинги. Прямая мутация допустима, но требует
        явного вызова :meth:`save`."""

        self._path: Path = settings_json_path()
        self.reload()

    @property
    def path(self) -> Path:
        """Путь к файлу ``settings_prompts.json``."""
        return self._path

    def reload(self) -> None:
        """Перечитывает файл с диска.

        Если файла нет, файл пуст или содержит не-dict — оставляет
        пустой список сеттингов и дефолтный URL. Ошибки JSON не
        поднимаются: вызывающий код сам решает, создать ли первый
        сеттинг (:meth:`~rpformatter.app.window.RPFormatterWindow._ensure_initial_setting`).
        """
        self.default_chat_url = "https://chat.deepseek.com/"
        self.default_google_ai_url = "https://google.com/ai"
        self.entries = []
        if not self._path.exists():
            return

        try:
            with open(self._path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            try:
                self._path.replace(self._path.with_suffix(".json.bad"))
            except OSError:
                pass
            return

        if not isinstance(data, dict):
            return

        default_ds = str(data.get("default_deepseek_chat_url", "")).strip()
        self.default_chat_url = default_ds or self.default_chat_url

        default_gai = str(data.get("default_google_ai_chat_url", "")).strip()
        self.default_google_ai_url = default_gai or self.default_google_ai_url

        for item in data.get("settings", []):
            if isinstance(item, dict) and item.get("title"):
                self.entries.append(SettingEntry.from_dict(item))

    def google_ai_urls_by_title(self) -> dict[str, str]:
        """Карта «название сеттинга → URL чата Google AI»."""
        return {
            e.title: (e.google_ai_chat_url or self.default_google_ai_url)
            for e in self.entries
            if e.title
        }

    # ----------------------------------------------------------------
    # Геттеры
    # ----------------------------------------------------------------

    def get_settings_titles(self) -> list[str]:
        """Список названий сеттингов в порядке из файла."""
        return [e.title for e in self.entries]

    def chat_urls_by_title(self) -> dict[str, str]:
        """Карта «название сеттинга → URL чата».

        Если у сеттинга нет своего URL — подставляется
        :attr:`default_chat_url`. Пустые названия пропускаются.
        """
        return {
            e.title: (e.deepseek_chat_url or self.default_chat_url)
            for e in self.entries
            if e.title
        }

    def warning_prompts_by_title(self) -> dict[str, str]:
        """Карта «название сеттинга → warning-промпт»."""
        return {e.title: e.warning_prompt for e in self.entries if e.title}

    def find_entry_by_title(self, title: str) -> SettingEntry | None:
        """Ищет сеттинг по названию. Пустая строка игнорируется."""
        target = (title or "").strip()
        if not target:
            return None
        for e in self.entries:
            if e.title == target:
                return e
        return None

    def get_player_character_names(self, title: str) -> list[str]:
        """Список полных имён управляемых персонажей сеттинга.

        Пустые имена пропускаются. Если сеттинга нет — пустой список.
        """
        entry = self.find_entry_by_title(title)
        if entry is None:
            return []
        return [c.full_name for c in entry.player_characters() if c.full_name]

    # ----------------------------------------------------------------
    # Сохранение
    # ----------------------------------------------------------------

    def save(
            self,
            entries: list[SettingEntry],
            default_chat_url: str,
            default_google_ai_url: str = "",
            *,
            renames: dict[str, str] | None = None,
    ) -> None:
        """Атомарно сохраняет сеттинги в JSON.

        Проверяет уникальность названий и непустоту перед записью. Если
        есть переименования (``renames``) — синхронизирует данные в
        :class:`CharactersStore` и :class:`TabDraftsStore`, перенося их
        из старого ключа в новый.

        Запись атомарная: сначала временный файл, потом ``replace``.

        Args:
            entries: Полный список сеттингов для сохранения.
            default_chat_url: URL чата по умолчанию.
            renames: Карта «старое название → новое». Нужна, чтобы
                связанные сторы знали, какие ключи переносить.

        Raises:
            ValueError: Если список пуст, содержит пустые названия или
                дубликаты.
        """
        titles = [e.title.strip() for e in entries]
        if not titles:
            raise ValueError("Нужен хотя бы один сеттинг")
        if any(not t for t in titles):
            raise ValueError("Название сеттинга не может быть пустым")
        if len(titles) != len(set(titles)):
            raise ValueError("Названия сеттингов должны быть уникальными")

        payload = {
            "default_deepseek_chat_url": (default_chat_url or "").strip()
                                         or "https://deepseek.com",
            "default_google_ai_chat_url": (default_google_ai_url or "").strip()
                                          or "https://google.com",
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
        self.default_google_ai_url = payload["default_google_ai_chat_url"]
        self.entries = deepcopy(entries)

        if renames:
            self._apply_renames(renames)

    def _apply_renames(self, renames: dict[str, str]) -> None:
        """Переносит данные в связанных сторах при переименовании сеттингов.

        Импорт сторов локальный — избегаем циклических зависимостей
        на уровне модуля (см. :mod:`characters_store` и
        :mod:`tab_drafts_store`).
        """
        from rpformatter.core.stores.characters_store import CharactersStore
        from rpformatter.core.stores.tab_drafts_store import TabDraftsStore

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
        """Сравнивает два списка сеттингов и находит переименования.

        Сравнение идёт по ``entry_id``: если у сеттинга из ``after`` есть
        тот же ``entry_id``, что у одного из ``before``, но название
        отличается — это переименование.

        Returns:
            Карта «старое название → новое». Пустая, если переименований нет.
        """
        old_by_id = {e.entry_id: e.title for e in before}
        renames: dict[str, str] = {}
        for entry in after:
            old_title = old_by_id.get(entry.entry_id)
            if old_title and old_title != entry.title:
                renames[old_title] = entry.title
        return renames

    def snapshot_entries(self) -> list[SettingEntry]:
        """Возвращает глубокую копию списка сеттингов.

        Нужна для сохранения «снимка до правок», чтобы потом вычислить
        переименования через :meth:`detect_renames`.
        """
        return deepcopy(self.entries)
