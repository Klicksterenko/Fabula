"""Стор управляемых персонажей, их обвеса и состояния мира.

Разделение данных:

- **Метаданные персонажа** (имя, дата рождения, пол, заметки, флаг ПК)
  живут в **лорбуке** — в :class:`~rpformatter.core.stores.SettingsPromptsStore`,
  в файле ``settings_prompts.json``. Стор их не хранит, а читает через
  :attr:`CharactersStore._lore_lookup` — колбэк, который прокидывает
  главное окно.
- **Обвес** (гардероб, пресеты, текущий наряд) — в этом сторе, отдельно
  для каждого персонажа. Хранится даже для тех, кто перестал быть
  управляемым, чтобы при возврате флага «Управляемый» данные не терялись.
- **Состояние мира** (дата, локация, мета-блок DeepSeek) — тоже здесь.

Ключи в ``QSettings`` — четыре отдельные карты по сеттингам:

- ``characters_map`` — какие персонажи управляемые в каждом сеттинге.
- ``current_character_map`` — выбранный персонаж.
- ``character_details_map`` — обвес по персонажам.
- ``world_state_map`` — дата/локация.

Формат значений — JSON-строки, чтобы структура была переносима между
платформами и удобна для отладки.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import QObject, QSettings, Signal

from rpformatter.core.stores.settings_store import load_json_dict
from rpformatter.core.world_time import (
    age_on,
    parse_birthday,
    parse_iso_date,
    split_character_name,
)


@dataclass
class CharactersSnapshot:
    """Снимок списка управляемых персонажей сеттинга.

    Используется UI-панелями вместо прямого доступа к словарям стора.
    Снимок не связан с внутренним состоянием — его мутация не влияет
    на данные стора.
    """

    characters: list[str]
    current_character: str


# Тип провайдера метаданных из лорбука:
# (prompt_key, character_name) -> dict | None
LoreLookup = Callable[[str, str], Optional[dict]]


class CharactersStore(QObject):
    """Состояние управляемых персонажей, обвеса и мира.

    Стор не знает о лорбуке напрямую — метаданные приходят через
    ``lore_lookup``. Это позволяет тестировать стор без файла
    ``settings_prompts.json`` и убирает циклическую зависимость между
    сторами.
    """

    ORG = "RPFormatter"
    APP = "App"

    character_details_updated = Signal(str, str)
    """Эмитится после сохранения обвеса: ``(prompt_key, character_name)``."""

    world_state_updated = Signal(str)
    """Эмитится после обновления даты/локации: ``(prompt_key)``."""

    characters_list_updated = Signal(str)
    """Эмитится, когда список управляемых персонажей изменился извне."""

    def __init__(
            self,
            settings: QSettings | None = None,
            lore_lookup: LoreLookup | None = None,
    ):
        """Загружает все четыре карты из ``QSettings``.

        Args:
            settings: Опциональный ``QSettings``.
            lore_lookup: Колбэк для получения метаданных персонажа
                из лорбука. Если ``None`` — метаданные недоступны,
                будут использоваться только поля из обвеса.
        """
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

    # ================================================================
    # Внутреннее
    # ================================================================

    def _ensure_prompt(self, prompt_key: str) -> None:
        """Гарантирует, что для сеттинга есть все четыре записи.

        Вызывается перед каждым чтением или записью. Не сохраняет
        изменения — они уйдут на диск при следующем :meth:`save`.
        """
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
        """Безопасно вызывает ``lore_lookup``.

        Любые исключения от провайдера игнорируются — метаданные
        считаются недоступными, вызывающий код использует fallback
        из локальных данных. Это изолирует стор от ошибок в главном окне.
        """
        if self._lore_lookup is None:
            return None
        try:
            return self._lore_lookup(prompt_key, character_name)
        except Exception:
            return None

    # ================================================================
    # Снимок списка
    # ================================================================

    def get_snapshot(self, prompt_key: str) -> CharactersSnapshot:
        """Возвращает снимок списка управляемых персонажей.

        Список — копия: вызывающий код может сортировать и фильтровать
        без побочных эффектов.
        """
        self._ensure_prompt(prompt_key)
        return CharactersSnapshot(
            characters=list(self.characters_map.get(prompt_key, [])),
            current_character=str(self.current_character_map.get(prompt_key, "")),
        )

    # ================================================================
    # Детали персонажа
    # ================================================================

    def get_character_details(self, prompt_key: str, character_name: str) -> dict:
        """Возвращает полные нормализованные детали персонажа.

        Источники данных, в порядке приоритета:

        1. **Лорбук** — имя, фамилия, дата рождения, пол, заметки,
           флаг управляемого.
        2. **Обвес** (``character_details_map``) — гардероб, пресеты,
           текущий наряд. Метаданные здесь могут остаться от старых
           версий и используются как fallback.
        3. **Парсинг полного имени** — если ни лорбук, ни обвес не дали
           имени и фамилии.

        Args:
            prompt_key: Название сеттинга.
            character_name: Полное имя персонажа.

        Returns:
            Словарь с ключами ``first_name``, ``last_name``, ``birth_date``,
            ``gender``, ``gender_custom``, ``notes``, ``is_player_character``,
            ``clothing_items``, ``clothing_presets``, ``current_outfit``.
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
        """Сводит данные из лорбука и обвеса в единый формат.

        Метаданные берутся в порядке лорбук → details → парсинг имени.
        ``gender`` валидируется по белому списку: ``"male"``, ``"female"``,
        ``"other"`` или пустая строка. Поле ``gender_custom`` используется,
        когда пол — «other», а в лорбуке указано конкретное описание
        (например, «небинарный»).

        Args:
            character_name: Полное имя (используется как fallback для
                извлечения first/last).
            details: Сырые данные обвеса из ``character_details_map``.
            lore: Метаданные из лорбука.

        Returns:
            Нормализованный словарь. Отсутствующие поля заполняются
            пустыми значениями, списки — пустыми списками.
        """
        data = dict(details or {})
        lore = dict(lore or {})

        # Имена: приоритет у лорбука
        first = str(lore.get("first_name", "") or data.get("first_name", "") or "").strip()
        last = str(lore.get("last_name", "") or data.get("last_name", "") or "").strip()
        if not first and not last:
            first, last = split_character_name(character_name)

        birth_date = str(lore.get("birth_date", "") or data.get("birth_date", "") or "").strip()

        gender = str(lore.get("gender", "") or data.get("gender", "") or "").strip()
        if gender not in {"male", "female", "other"}:
            gender = ""

        gender_custom = str(data.get("gender_custom", "") or "").strip()
        if gender == "other" and not gender_custom:
            gender_custom = str(lore.get("gender_custom", "") or "").strip()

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
        """Сохраняет обвес персонажа.

        Принимает только три поля: ``clothing_items``, ``clothing_presets``,
        ``current_outfit``. Всё остальное игнорируется — метаданные живут
        в лорбуке, дублировать их здесь не нужно.

        После записи эмитит :attr:`character_details_updated`.

        Args:
            prompt_key: Название сеттинга.
            character_name: Полное имя персонажа.
            details: Словарь с обвесом. Отсутствующие поля становятся
                пустыми списками.
        """
        self._ensure_prompt(prompt_key)

        clean = {
            "clothing_items": details.get("clothing_items", []) or [],
            "clothing_presets": details.get("clothing_presets", {}) or [],
            "current_outfit": details.get("current_outfit", []) or [],
        }
        self.character_details_map[prompt_key][character_name] = clean

        self.save()
        self.character_details_updated.emit(prompt_key, character_name)

    # ================================================================
    # Состояние мира
    # ================================================================

    def get_world_state(self, prompt_key: str) -> dict:
        """Возвращает сохранённое состояние мира для сеттинга.

        Returns:
            Словарь с ключами ``iso_date``, ``location``, ``datetime_raw``.
            Все поля — строки, возможно пустые.
        """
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
        """Обновляет состояние мира, если оно изменилось.

        Сравнивает новое состояние с текущим: если они совпадают, ничего
        не сохраняет и не эмитит сигнал. Это защищает от лишних записей
        при повторных мета-блоках с той же датой.

        Args:
            prompt_key: Название сеттинга.
            iso_date: Дата в формате ISO (``ГГГГ-ММ-ДД``) или пустая строка.
            location: Локация из мета-блока.
            datetime_raw: Сырая строка даты и времени для отладки.

        Returns:
            ``True``, если состояние изменилось и было сохранено.
        """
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

    # ================================================================
    # Ярлыки и возраст
    # ================================================================

    @staticmethod
    def gender_label(details: dict) -> str:
        """Возвращает человекочитаемый ярлык пола.

        Для ``gender == "other"`` приоритет у ``gender_custom`` —
        если он заполнен, показывается он, иначе «Другой».
        """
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

    def get_gender(self, prompt_key: str, character_name: str) -> str | None:
        """Возвращает ``"male"`` / ``"female"`` для персонажа, иначе ``None``.

        Используется шаблонами для подстановки ``{GenderVarN}``: если
        пол известен — берётся соответствующий вариант, иначе мужской
        (фолбэк для ``"other"`` и «не указан»).

        Источник — :meth:`get_character_details`: он уже сводит
        метаданные из лорбука и обвеса, так что метод не дублирует
        логику приоритетов.

        Args:
            prompt_key: Название сеттинга.
            character_name: Полное имя персонажа.

        Returns:
            ``"male"``, ``"female"`` или ``None``.
        """
        if not (prompt_key and character_name):
            return None
        details = self.get_character_details(prompt_key, character_name)
        gender = details.get("gender", "")
        if gender in ("male", "female"):
            return gender
        return None

    def display_age(self, prompt_key: str, character_name: str) -> int | None:
        """Считает возраст персонажа на дату мира.

        Требует и дату рождения, и дату мира. Если хоть одна из них
        отсутствует или не парсится — возвращает ``None``.

        Returns:
            Возраст в годах или ``None``.
        """
        details = self.get_character_details(prompt_key, character_name)
        birth = parse_birthday(details.get("birth_date", ""))
        world = parse_iso_date(self.get_world_state(prompt_key).get("iso_date", ""))
        if birth is None or world is None:
            return None
        return age_on(birth, world)

    # ================================================================
    # Список управляемых персонажей
    # ================================================================

    def set_current_character(self, prompt_key: str, name: str) -> None:
        """Запоминает выбранного персонажа для сеттинга.

        Args:
            prompt_key: Название сеттинга.
            name: Полное имя. Пустая строка — «никто не выбран».
        """
        self._ensure_prompt(prompt_key)
        self.current_character_map[prompt_key] = name or ""
        self.save()

    def sync_player_characters(self, prompt_key: str, names: list[str]) -> None:
        """Синхронизирует список управляемых персонажей с лорбуком.

        Вызывается главным окном после сохранения сеттинга. Если список
        не изменился — ничего не делает.

        **Важно:** обвес (``character_details_map``) не удаляется для
        персонажей, которых убрали из списка. Если пользователь снова
        поставит галочку «Управляемый» — вся одежда и наряды вернутся.

        Дубликаты в ``names`` схлопываются с сохранением порядка первого
        появления. Пустые строки отбрасываются.

        После успешного обновления эмитит :attr:`characters_list_updated`.

        Args:
            prompt_key: Название сеттинга.
            names: Список полных имён управляемых персонажей.
        """
        self._ensure_prompt(prompt_key)

        cleaned = [n.strip() for n in names if n and n.strip()]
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

    # ================================================================
    # Совместимость (не используется UI)
    # ================================================================

    def add_character(self, prompt_key: str, name: str) -> None:
        """Устаревший метод. Оставлен для обратной совместимости.

        Раньше использовался, когда список управляемых персонажей
        редактировался вручную. Сейчас источник истины — лорбук, а список
        приходит через :meth:`sync_player_characters`.
        """
        self._ensure_prompt(prompt_key)
        name = (name or "").strip()
        if not name or name in self.characters_map[prompt_key]:
            return
        self.characters_map[prompt_key].append(name)
        self.current_character_map[prompt_key] = name
        self.save()
        self.characters_list_updated.emit(prompt_key)

    def rename_character(self, prompt_key: str, old_name: str, new_name: str) -> None:
        """Переименовывает персонажа и переносит его обвес.

        Список и карта обвеса обновляются согласованно. Если переименован
        текущий персонаж — обновляется и указатель текущего.
        """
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
            self.character_details_map[prompt_key][new_name] = (
                self.character_details_map[prompt_key].pop(old_name)
            )

        if self.current_character_map.get(prompt_key) == old_name:
            self.current_character_map[prompt_key] = new_name

        self.save()
        self.characters_list_updated.emit(prompt_key)

    def reorder_characters(self, prompt_key: str, ordered_names: list[str]) -> None:
        """Меняет порядок управляемых персонажей.

        Игнорируется, если новый список не совпадает по составу
        с текущим — переупорядочивание допустимо, удаление через этот
        метод нет.
        """
        if prompt_key not in self.characters_map:
            return
        current = self.characters_map[prompt_key]
        if set(ordered_names) != set(current):
            return
        self.characters_map[prompt_key] = ordered_names
        self.save()

    def delete_character(self, prompt_key: str, name: str) -> None:
        """Удаляет персонажа из управляемых.

        Обвес тоже удаляется — в отличие от :meth:`sync_player_characters`,
        где обвес сохраняется как «архив». Этот метод для явного удаления
        из UI, а не для снятия галочки.
        """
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
        """Переносит все данные из одного сеттинга в другой.

        Используется при переименовании сеттинга. Игнорируется, если
        исходного ключа нет или целевой уже существует — не перезаписываем
        существующие данные.
        """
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
        """Проверяет, что текущий персонаж валиден для списка.

        Если текущий не входит в список управляемых (или список пуст) —
        выбирает первого доступного и сохраняет это. Вызывается панелью
        персонажей перед обновлением UI.

        Returns:
            Актуальное имя текущего персонажа (возможно, пустая строка).
        """
        snap = self.get_snapshot(prompt_key)
        if snap.current_character and snap.current_character in snap.characters:
            return snap.current_character
        if snap.characters:
            self.current_character_map[prompt_key] = snap.characters[0]
        else:
            self.current_character_map[prompt_key] = ""
        self.save()
        return self.current_character_map[prompt_key]

    # ================================================================
    # Сохранение
    # ================================================================

    def save(self) -> None:
        """Пишет все четыре карты в ``QSettings`` как JSON.

        Вызывается автоматически после каждой мутации. Публичный метод —
        на случай принудительной синхронизации, например при закрытии
        окна.
        """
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
