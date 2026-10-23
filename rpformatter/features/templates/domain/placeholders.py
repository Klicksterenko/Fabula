"""Домен шаблонов: разбор и подстановка плейсхолдеров.

Модуль — часть домена фичи templates: чистые функции без зависимости
от Qt. Работает с двумя категориями плейсхолдеров:

- **Системные** — :data:`_SYSTEM_PLACEHOLDERS`. Разрешаются
  автоматически из контекста приложения: ``{CurrentCharacter}`` —
  текущий персонаж, ``{CurrentCharacterS}`` — его имя без фамилии.
- **Пользовательские** — ``{Character}``, ``{Character2}``, ... —
  имена других персонажей, которые пользователь выбирает вручную
  в выпадающих списках перед вставкой шаблона.

Плейсхолдеры ``{CharacterN}`` нумеруются от 1 (или без числа, что
эквивалентно ``{Character}``). Номера позволяют в одном шаблоне
подставить нескольких разных персонажей одновременно.
"""

from __future__ import annotations

import re


"""Домен шаблонов: разбор и подстановка плейсхолдеров. ..."""

_SYSTEM_PLACEHOLDERS = frozenset({"CurrentCharacter", "CurrentCharacterS"})
"""Плейсхолдеры, которые разрешаются автоматически.

Такие имена не показываются в UI выбора персонажей: их значения
приходят из контекста редактора — текущий персонаж и его первое
имя.
"""

_CHARACTER_PATTERN = re.compile(r"\{Character(\d*)\}")
"""Регулярное выражение для поиска плейсхолдеров ``{CharacterN}``.

Захватывает числовой суффикс (может быть пустым). Соответствует
и ``{Character}``, и ``{Character1}``, и ``{Character10}``.
"""

_GENDER_VAR_PATTERN = re.compile(r"\{GenderVar(\d*)\}")
"""Регулярное выражение для ``{GenderVarN}``. Захватывает суффикс."""

_GENDER_VAR_BUTTONS = (
    ("CurrentCharacter", "Текущий персонаж (полное имя)"),
    ("CurrentCharacterS", "Текущий персонаж (только имя)"),
    ("Character", "Другой персонаж (выбирается при вставке)"),
    ("GenderVar1", "Гендерный вариант для {Character}"),
    ("GenderVar2", "Гендерный вариант для {Character2} (или текущего)"),
)

EDITOR_PLACEHOLDER_BUTTONS = _GENDER_VAR_BUTTONS
"""Пары ``(имя, подсказка)`` для панели вставки плейсхолдеров в редакторе.

Кнопки ``{Character2}``, ``{Character3}`` убраны — вместо них добавлены
``{GenderVar1}``, ``{GenderVar2}``. При необходимости ``{CharacterN}``
всё ещё можно ввести вручную — рендерер его поддерживает.
"""


def extract_character_placeholders(text: str) -> list[str]:
    """... (без изменений) ..."""
    seen: list[str] = []
    for num in _CHARACTER_PATTERN.findall(text):
        name = "Character" if num == "" else f"Character{num}"
        if name not in seen:
            seen.append(name)
    return seen


def extract_gender_var_placeholders(text: str) -> list[str]:
    """Находит уникальные ``{GenderVarN}`` в тексте, в порядке появления.

    Returns:
        Имена вида ``["GenderVar1", "GenderVar2"]`` (без скобок).
        ``{GenderVar}`` нормализуется в ``GenderVar`` (без числа).
    """
    seen: list[str] = []
    for num in _GENDER_VAR_PATTERN.findall(text):
        name = "GenderVar" if num == "" else f"GenderVar{num}"
        if name not in seen:
            seen.append(name)
    return seen


def associated_character_placeholder(gender_var_name: str) -> str:
    """Возвращает каноническое имя связанного ``{CharacterN}``.

    ``GenderVar`` и ``GenderVar1`` → ``Character1``;
    ``GenderVar2`` → ``Character2``; и т.д.

    Связь используется, чтобы понять, чей гендер брать для варианта:
    пользователь выбирает персонажа в ``{CharacterN}``, а ``{GenderVarN}``
    автоматически подхватывает его пол. Если связанного ``{CharacterN}``
    в шаблоне нет — берётся текущий персонаж.
    """
    suffix = gender_var_name[len("GenderVar"):]
    if suffix in ("", "1"):
        return "Character1"
    return f"Character{suffix}"


def render_template(text: str, values: dict[str, str]) -> str:
    """... (без изменений: работает для любых ``{Name}``) ..."""
    result = text
    for name in sorted(values, key=len, reverse=True):
        result = result.replace("{" + name + "}", values[name])
    return result


def is_system_placeholder(name: str) -> bool:
    """... (без изменений) ..."""
    return name in _SYSTEM_PLACEHOLDERS


def extract_character_placeholders(text: str) -> list[str]:
    """Находит уникальные плейсхолдеры ``{CharacterN}`` в тексте.

    Возвращает имена без фигурных скобок, в порядке первого появления.
    Используется в UI, чтобы построить по одному выпадающему списку
    на каждый уникальный плейсхолдер: если ``{Character}`` встречается
    в шаблоне три раза, пользователь всё равно выбирает персонажа
    один раз — везде подставится одно и то же имя.

    Args:
        text: Текст шаблона.

    Returns:
        Список имён вида ``["Character", "Character2", "Character5"]``
        в порядке появления. Пустой, если плейсхолдеров нет.
    """
    seen: list[str] = []
    for num in _CHARACTER_PATTERN.findall(text):
        name = "Character" if num == "" else f"Character{num}"
        if name not in seen:
            seen.append(name)
    return seen


def render_template(text: str, values: dict[str, str]) -> str:
    """Подставляет значения в плейсхолдеры вида ``{Name}``.

    Порядок подстановки важен: ключи сортируются по убыванию длины,
    чтобы ``{Character1}`` не сработал раньше ``{Character10}`` и не
    съел часть имени. Без сортировки ``{Character1}`` заменилось бы
    в ``{Character10}`` первым, и осталось бы ``0}`` в тексте.

    Заменяются только те плейсхолдеры, для которых есть значение в
    ``values``. Остальные остаются в тексте как есть — это осознанное
    поведение: пользователь увидит неразрешённый плейсхолдер и
    поймёт, что где-то не заполнил параметр.

    Args:
        text: Текст шаблона с плейсхолдерами.
        values: Карта имён плейсхолдеров (без скобок) в их значения.

    Returns:
        Текст с подставленными значениями.
    """
    result = text
    for name in sorted(values, key=len, reverse=True):
        result = result.replace("{" + name + "}", values[name])
    return result


def is_system_placeholder(name: str) -> bool:
    """Проверяет, является ли плейсхолдер системным.

    Системные плейсхолдеры разрешаются автоматически и не показываются
    в UI выбора персонажа. Сейчас не используется в активном коде, но
    полезен как публичный предикат для будущих расширений (например,
    если добавим валидацию шаблонов при сохранении).

    Args:
        name: Имя плейсхолдера без скобок.

    Returns:
        ``True``, если имя входит в :data:`_SYSTEM_PLACEHOLDERS`.
    """
    return name in _SYSTEM_PLACEHOLDERS
