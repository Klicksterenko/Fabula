"""Дата мира из мета-блока DeepSeek и возраст персонажа."""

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

_NUMERIC_DATE = re.compile(
    r"(?<!\d)(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{2,4})(?!\d)"
)
_ISO_DATE = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_RU_DATE = re.compile(
    r"(?<!\d)(\d{1,2})\s+([А-Яа-яЁё]+)\s+(\d{4})(?!\d)",
    re.IGNORECASE,
)


def _year(raw: str) -> int:
    year = int(raw)
    if year < 100:
        year += 2000 if year < 70 else 1900
    return year


def _safe_date(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_world_date(datetime_raw: str) -> Optional[date]:
    """Достаёт календарную дату из хвоста мета-блока DeepSeek.
    Поддерживает ВСЕ известные форматы (включая OOC: и квадратные скобки).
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
    text = (value or "").strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def format_iso_date(value: date | None) -> str:
    if value is None:
        return ""
    return value.isoformat()


def format_display_date(value: date | None) -> str:
    if value is None:
        return ""
    return value.strftime("%d.%m.%Y")


def age_on(birth: date, as_of: date) -> int:
    years = as_of.year - birth.year
    if (as_of.month, as_of.day) < (birth.month, birth.day):
        years -= 1
    return years


def compose_character_name(first_name: str, last_name: str) -> str:
    return " ".join(part for part in (first_name.strip(), last_name.strip()) if part)


def split_character_name(full_name: str) -> tuple[str, str]:
    parts = (full_name or "").strip().split(None, 1)
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], parts[1]


def get_birthday(birth: date | None) -> str:
    if birth is None:
        return ""
    return birth.isoformat()


def parse_birthday(birth_str: str) -> Optional[date]:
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
    if birth is None:
        return ""
    return birth.strftime("%Y-%m-%d")