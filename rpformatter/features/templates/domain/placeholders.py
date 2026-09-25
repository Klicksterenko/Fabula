from __future__ import annotations

import re

_SYSTEM_PLACEHOLDERS = frozenset({"CurrentCharacter", "CurrentCharacterS"})
_CHARACTER_PATTERN = re.compile(r"\{Character(\d*)\}")


def extract_character_placeholders(text: str) -> list[str]:
    """Возвращает уникальные плейсхолдеры {CharacterN} в порядке первого появления."""
    seen: list[str] = []
    for num in _CHARACTER_PATTERN.findall(text):
        name = "Character" if num == "" else f"Character{num}"
        if name not in seen:
            seen.append(name)
    return seen


def render_template(text: str, values: dict[str, str]) -> str:
    """Подставляет значения в плейсхолдеры вида {Name}.

    Ключи сортируются по убыванию длины, чтобы {Character1}
    не съел префикс {Character10} и ему подобных.
    """
    result = text
    for name in sorted(values, key=len, reverse=True):
        result = result.replace("{" + name + "}", values[name])
    return result


def is_system_placeholder(name: str) -> bool:
    return name in _SYSTEM_PLACEHOLDERS
