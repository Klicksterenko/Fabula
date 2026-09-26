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
    """Путь к ``settings_prompts.json``.

    Порядок поиска:

    1. **Рядом с ``.exe``** — приоритет у внешнего файла, чтобы
       пользователь мог править конфиг без пересборки.
    2. **В каталоге PyInstaller onefile** — если рядом с exe нет,
       берётся встроенный ресурс.
    3. **В ``<project>/public/``** — при запуске из исходников.
    4. **Рядом с этим модулем** — fallback для старых установок.

    Returns:
        Путь к файлу. Файл может не существовать — вызывающий код
        сам решает, как реагировать.
    """
    name = "settings_prompts.json"
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        next_to_exe = exe_dir / name
        if next_to_exe.is_file():
            return next_to_exe
        base = getattr(sys, "_MEIPASS", None)
        if base:
            return Path(base) / name
        return exe_dir / name

    project_root = Path(__file__).resolve().parents[2]
    candidate = project_root / "public" / name
    if candidate.is_file():
        return candidate

    return Path(__file__).resolve().parent / name
