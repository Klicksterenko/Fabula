"""Пути к пользовательским данным приложения.

``settings_prompts.json`` живёт в ``%LOCALAPPDATA%\\Fabula``: вне проекта
и вне папки установки, поэтому переживает обновления и не попадает в сборку.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_SETTINGS_NAME = "settings_prompts.json"


def user_data_dir() -> Path:
    """Локальная папка данных пользователя. Создаётся при первом обращении."""
    base = os.environ.get("LOCALAPPDATA")
    path = Path(base) / "Fabula" if base else Path.home() / ".fabula"
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_json_path() -> Path:
    """Путь к ``settings_prompts.json``. Один раз переносит старый файл."""
    target = user_data_dir() / _SETTINGS_NAME
    if not target.exists():
        _migrate(target)
    return target


def _legacy_paths() -> list[Path]:
    """Где файл лежал в прежних версиях, в порядке приоритета."""
    if getattr(sys, "frozen", False):
        return [Path(sys.executable).resolve().parent / _SETTINGS_NAME]
    core = Path(__file__).resolve().parent
    return [core.parents[1] / "public" / _SETTINGS_NAME, core / _SETTINGS_NAME]


def _migrate(target: Path) -> None:
    """Переносит первый исправный старый файл в ``target``.

    Оригинал удаляется только после успешной записи копии. Ошибки записи
    не глушатся: иначе приложение создало бы пустой сеттинг поверх переноса.
    Повреждённый файл пропускается и остаётся на месте.
    """
    for source in _legacy_paths():
        if not source.is_file():
            continue
        try:
            raw = source.read_bytes()
            json.loads(raw.decode("utf-8-sig"))
        except ValueError:
            print(f"[Settings] повреждён, не переношу: {source}")
            continue

        temp = target.with_suffix(".json.tmp")
        temp.write_bytes(raw.removeprefix(b"\xef\xbb\xbf"))
        temp.replace(target)
        try:
            source.unlink()
        except OSError:
            print(f"[Settings] перенесён, но старый файл не удалён: {source}")
        print(f"[Settings] перенесён: {source} -> {target}")
        return
