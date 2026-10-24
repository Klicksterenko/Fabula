"""Определение путей к файлам ресурсов приложения.

Модуль решает одну задачу: найти файл ресурса в трёх окружениях —
собранном PyInstaller-приложении, режиме разработки и fallback'е.
Используется сторами для файлов, которые пишутся и читаются на диске
вне `QSettings` (например, `settings_prompts.json`).
"""

from __future__ import annotations

import sys
from pathlib import Path


def settings_json_path() -> Path:
    """Путь к ``settings_prompts.json`` (для чтения и записи).

    Правила:
    - frozen: файл всегда рядом с exe. Если рядом нет — дефолт
      копируется из бандла (``_MEIPASS/public/`` или ``_MEIPASS/``).
    - IDE: ``<project>/public/settings_prompts.json``.
    - Fallback: рядом с модулем.
    """
    name = "settings_prompts.json"

    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        user_path = exe_dir / name

        if user_path.is_file():
            return user_path

        bundled = _find_bundled_default(name)
        if bundled is not None:
            try:
                user_path.write_text(
                    bundled.read_text(encoding="utf-8"), encoding="utf-8"
                )
                return user_path
            except OSError:
                return bundled

        return user_path

    project_root = Path(__file__).resolve().parents[2]
    candidate = project_root / "public" / name
    if candidate.is_file():
        return candidate

    return Path(__file__).resolve().parent / name


def _find_bundled_default(name: str) -> Path | None:
    """Ищет вшитый дефолт в бандле, перебирая известные раскладки."""
    meipass = getattr(sys, "_MEIPASS", None)
    if not meipass:
        return None
    root = Path(meipass)
    for candidate in (
            root / "public" / name,
            root / name,
            root / "rpformatter" / name,
    ):
        if candidate.is_file():
            return candidate
    return None
