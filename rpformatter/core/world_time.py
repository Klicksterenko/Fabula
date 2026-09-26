"""Парсинг дат мира из мета-блока DeepSeek и работа с возрастом персонажа.

Модуль — часть **домена**: чистые функции без зависимости от Qt.
Его используют:

- :class:`~rpformatter.core.stores.CharactersStore` — для вычисления
  возраста персонажа на дату мира и для разбора даты рождения.
- :mod:`~rpformatter.app.window` — для разбора мета-блока, пришедшего
  из JS-моста DeepSeek.

Основная сложность — формат даты. DeepSeek возвращает дату в свободной
форме, и она может выглядеть по-разному:

- ``02.06.1980`` — числовой формат с точками.
- ``1980-06-02`` — ISO.
- ``2 июня 1980`` — русский текстовый формат.
- ``OOC: 13:20, 02.06.1980`` — с префиксом OOC.
- ``[Гров] — 13:20, 02.06.1980`` — с локацией в квадратных скобках.

:func:`parse_world_date` пробует распознать все эти варианты
последовательно.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Optional

_MONTHS_RU: tuple[tuple[str, int], ...] = (
    ("январ", 1),
    ("феврал", 2),
    ("март", 3),
    ("апрел", 4),
    ("ма[йяе]", 5),
    ("июн", 6),
    ("июл", 7),
    ("август", 8),
    ("сентябр", 9),
    ("октябр", 10),
    ("ноябр", 11),
    ("декабр", 12),
)
"""Сопоставление корней русских названий месяцев с их номерами.

Корни, а не полные названия: в мета-блоке месяц может стоять в любом
падеже («июня», «июне», «мая», «мае»). Регулярные выражения
``ма[йяе]`` и подобные покрывают все падежные формы.
"""

_NUMERIC_DATE = re.compile(
    r"(?<!\d)(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{2,4})(?!\d)"
)
"""Числовая дата с разделителями ``.``, ``-``, ``/``: ``02.06.1980``."""

_ISO_DATE = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
"""ISO-дата: ``1980-06-02``. Проверяется до числовой, иначе ``1980``
может быть распознано как день."""

_RU_DATE = re.compile(
    r"(?<!\d)(\d{1,2})\s+([А-Яа-яЁё]+)\s+(\d{4})(?!\d)",
    re.IGNORECASE,
)
"""Русский формат: ``2 июня 1980``."""


def _year(raw: str) -> int:
    """Нормализует двузначный год в четырёхзначный.

    Порог — 1970: числа меньше 70 означают 20XX, иначе 19XX. Это
    стандартная эвристика для парсинга коротких дат.

    Args:
        raw: Год как строка, двузначный или четырёхзначный.

    Returns:
        Год в диапазоне 1900–2099.
    """
    year = int(raw)
    if year < 100:
        year += 2000 if year < 70 else 1900
    return year


def _safe_date(year: int, month: int, day: int) -> Optional[date]:
    """Создаёт дату, возвращая ``None`` вместо исключения.

    ``datetime.date`` поднимает ``ValueError`` для невалидных дат
    (например, 30 февраля). При парсинге свободного текста такие
    значения встречаются, и это не ошибка — просто не дата.
    """
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_world_date(datetime_raw: str) -> Optional[date]:
    """Извлекает календарную дату из мета-блока DeepSeek.

    Последовательно применяет три стратегии разбора (ISO, числовая,
    русская). Первая успешная побеждает. Порядок важен: ISO идёт
    первым, потому что ``1980-06-02`` может быть распарсено как
    «день=1980, месяц=6, год=02» в числовой стратегии.

    Перед разбором от строки отсекаются префиксы:

    - ``OOC:`` / ``ooc:`` в начале.
    - ``[<текст>] -`` — локация в квадратных скобках с тире.

    Args:
        datetime_raw: Сырая строка из мета-блока. Может содержать
            только время без даты — тогда возвращается ``None``.

    Returns:
        Объект :class:`datetime.date` или ``None``, если дату
        распознать не удалось.
    """
    text = (datetime_raw or "").strip()
    if not text:
        return None

    # 1. Убираем префиксы OOC: / ooc: / [ ... ] —
    text = re.sub(r"^\s*OOC:\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^\s*ooc:\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^\s*\[.*?\]\s*-\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^\s*(?:\[.*?\]\s*-\s*)?", "", text, flags=re.IGNORECASE)

    iso = _ISO_DATE.search(text)
    if iso:
        parsed = _safe_date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        if parsed:
            return parsed

    numeric = _NUMERIC_DATE.search(text)
    if numeric:
        day, month, year = int(numeric.group(1)), int(numeric.group(2)), _year(numeric.group(3))
        # Пробуем как ДД.ММ.ГГГГ, потом как ММ.ДД.ГГГГ — на случай
        # американского формата, если первый вариант невалиден.
        parsed = _safe_date(year, month, day)
        if parsed is None:
            parsed = _safe_date(year, day, month)
        if parsed:
            return parsed

    ru = _RU_DATE.search(text)
    if ru:
        day = int(ru.group(1))
        month_word = ru.group(2).lower()
        year = int(ru.group(3))
        for pattern, month in _MONTHS_RU:
            if re.match(f"^{pattern}", month_word):
                parsed = _safe_date(year, month, day)
                if parsed:
                    return parsed
                break

    return None


def parse_iso_date(value: str) -> Optional[date]:
    """Парсит строку в формате ``ГГГГ-ММ-ДД``.

    Полный синоним :func:`parse_birthday` — обе функции появились
    в разное время для разных вызывающих, но делают одно и то же.

    Args:
        value: Строка с датой.

    Returns:
        :class:`datetime.date` или ``None``.
    """
    text = (value or "").strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def format_iso_date(value: date | None) -> str:
    """Форматирует дату в ISO-строку.

    ``None`` превращается в пустую строку — удобно для подстановки
    в JSON без разветвлений.
    """
    if value is None:
        return ""
    return value.isoformat()


def format_display_date(value: date | None) -> str:
    """Форматирует дату для отображения пользователю: ``ДД.ММ.ГГГГ``.

    ``None`` превращается в пустую строку.
    """
    if value is None:
        return ""
    return value.strftime("%d.%m.%Y")


def age_on(birth: date, as_of: date) -> int:
    """Считает возраст на заданную дату.

    Учитывает день и месяц: если день рождения ещё не наступил
    в текущем году, возраст на год меньше.

    Args:
        birth: Дата рождения.
        as_of: Дата, на которую считается возраст.

    Returns:
        Полное число лет. Может быть отрицательным, если ``as_of``
        раньше ``birth`` — валидация не выполняется.
    """
    years = as_of.year - birth.year
    if (as_of.month, as_of.day) < (birth.month, birth.day):
        years -= 1
    return years


def compose_character_name(first_name: str, last_name: str) -> str:
    """Собирает полное имя из частей.

    Пустые части пропускаются, лишние пробелы схлопываются. Если
    обе части пусты — возвращается пустая строка.
    """
    return " ".join(part for part in (first_name.strip(), last_name.strip()) if part)


def split_character_name(full_name: str) -> tuple[str, str]:
    """Разбирает полное имя на имя и фамилию.

    Разделение по первому пробелу: всё до первого пробела — имя,
    остальное — фамилия. Если пробела нет, вторым элементом
    возвращается пустая строка.

    Args:
        full_name: Полное имя, например ``"Кристина Мракс"``.

    Returns:
        Кортеж ``(имя, фамилия)``. Для строки без пробела —
        ``("Имя", "")``. Для пустой строки — ``("", "")``.
    """
    parts = (full_name or "").strip().split(None, 1)
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], parts[1]


def get_birthday(birth: date | None) -> str:
    """Возвращает ISO-строку дня рождения.

    Полный синоним :func:`format_iso_date`. Оставлен для обратной
    совместимости: исторически рядом с :func:`parse_birthday` жил
    парный геттер, и по смыслу это «прочитать день рождения», а не
    «отформатировать дату».
    """
    if birth is None:
        return ""
    return birth.isoformat()


def parse_birthday(birth_str: str) -> Optional[date]:
    """Парсит день рождения из строки ``ГГГГ-ММ-ДД``.

    Полный синоним :func:`parse_iso_date`. Оставлен для парности
    с :func:`get_birthday`.
    """
    if not birth_str:
        return None
    text = birth_str.strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def format_birthday(birth: date | None) -> str:
    """Форматирует день рождения в ISO-строку ``ГГГГ-ММ-ДД``.

    Отличие от :func:`format_iso_date` только в семантике имени —
    обе возвращают одно и то же.
    """
    if birth is None:
        return ""
    return birth.strftime("%Y-%m-%d")
