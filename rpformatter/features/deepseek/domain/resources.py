from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative_path: str) -> Path:
    """Абсолютный путь к ресурсу проекта (учитывает PyInstaller _MEIPASS)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = Path.cwd()
    return base / relative_path


def public_root() -> Path:
    return resource_path("public")


def js_dir() -> Path:
    return public_root() / "js"


def regenerate_template_path() -> Path:
    return public_root() / "opencv" / "void-reset.png"