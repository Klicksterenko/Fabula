from __future__ import annotations

import sys
from pathlib import Path


def _load_qss(filename: str) -> str:
    """Загружает стиль из styles/ (dev) или из корня ресурсов (exe)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dir = Path(sys._MEIPASS)
    else:
        base_dir = Path(__file__).parent.parent  # app/

    candidates = [base_dir / "styles" / filename, base_dir / filename]
    for path in candidates:
        if path.exists():
            try:
                return path.read_text(encoding="utf-8").strip()
            except Exception as exc:
                return f"/* Ошибка загрузки {filename} из {path}: {exc} */"
    return f"/* Не найден {filename} в {candidates} */"


EDITOR_QSS = _load_qss("editor.qss")
CHARACTERS_QSS = _load_qss("characters.qss")
NOTES_QSS = _load_qss("notes.qss")
CHAT_QSS = _load_qss("chat.qss")
SPLITTER_QSS = _load_qss("splitter.qss")
CURRENT_CHARACTER_INFO_QSS = _load_qss("current_character_info.qss")
NOTES_POPUP_QSS = _load_qss("notes_popup.qss")
CHARACTER_EDITOR_DIALOG_QSS = _load_qss("character_editor.qss")
ITEM_EDITOR_DIALOG_QSS = _load_qss("item_editor_dialog.qss")
HISTORY_DIALOG_QSS = _load_qss("history_dialog.qss")
TEMPLATE_DIALOG_QSS = _load_qss("template_dialog.qss")
TEMPLATES_POPUP_QSS = _load_qss("templates_popup.qss")
SETTINGS_DIALOG_QSS = _load_qss("settings_dialog.qss")
APP_PREFERENCES_DIALOG_QSS = _load_qss("app_preferences_dialog.qss")
FIND_REPLACE_BAR_QSS = _load_qss("find_replace_bar.qss")
