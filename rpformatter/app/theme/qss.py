"""Загрузка таблиц стилей Qt из ``.qss``-файлов.

Модуль предоставляет одну функцию :func:`_load_qss` и набор
модульных констант — по одной на каждый тематический файл. Файлы
ищутся в двух местах: ``app/styles/`` и корне рядом с ``app/``;
это покрывает и разработку, и упакованный PyInstaller-вариант.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _load_qss(filename: str) -> str:
    """Читает QSS-файл из ресурсов приложения.

    Порядок поиска:

    1. ``styles/<filename>`` в корне ресурсов.
    2. ``<filename>`` в корне ресурсов.

    Корень ресурсов — ``sys._MEIPASS`` для упакованного приложения
    или директория ``app/`` при запуске из исходников.

    Args:
        filename: Имя файла, например ``"editor.qss"``.

    Returns:
        Содержимое файла (обёрнутое в комментарий-заглушку при ошибке
        чтения) либо QSS-комментарий о том, что файл не найден. Ошибка
        не поднимается: приложение продолжает работать с частично
        применёнными стилями.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dir = Path(sys._MEIPASS)
    else:
        base_dir = Path(__file__).parent.parent  # app/

    candidates = [
        base_dir / "styles" / filename,
        base_dir / filename,
        base_dir / "rpformatter" / "app" / "styles" / filename,
        base_dir / "rpformatter" / "app" / filename,
    ]

    for path in candidates:
        if path.exists():
            try:
                return path.read_text(encoding="utf-8").strip()
            except Exception as exc:
                return f"/* Ошибка загрузки {filename} из {path}: {exc} */"
    return f"/* Не найден {filename} в {candidates} */"


# ---------------------------------------------------------------------------
# Публичные QSS-константы
# ---------------------------------------------------------------------------
# Каждая соответствует одноимённому .qss-файлу в app/styles/.

EDITOR_QSS = _load_qss("editor.qss")
"""Стили панели редактора и вкладок."""

CHARACTERS_QSS = _load_qss("characters.qss")
"""Стили панели персонажей и списка лорбука."""

NOTES_QSS = _load_qss("notes.qss")
"""Стили вкладки-заметки."""

CHAT_QSS = _load_qss("chat.qss")
"""Стили панели DeepSeek WebView."""

SPLITTER_QSS = _load_qss("splitter.qss")
"""Стили разделителей главного окна."""

CURRENT_CHARACTER_INFO_QSS = _load_qss("current_character_info.qss")
"""Стили верхней панели с информацией о персонаже."""

NOTES_POPUP_QSS = _load_qss("notes_popup.qss")
"""Стили всплывающего окна заметок."""

SETTINGS_POPUP_QSS = _load_qss("settings_popup.qss")
"""Стили всплывающего окна выбора сеттингов"""

SETTINGS_DIALOG_QSS = _load_qss("settings_dialog.qss")
"""Стили редактора сеттингов."""

CHARACTER_EDITOR_DIALOG_QSS = _load_qss("character_editor_dialog.qss")
"""Стили редактора персонажа."""

ITEM_EDITOR_DIALOG_QSS = _load_qss("item_editor_dialog.qss")
"""Стили диалога предмета одежды."""

HISTORY_DIALOG_QSS = _load_qss("history_dialog.qss")
"""Стили диалога истории сборок."""

TEMPLATE_DIALOG_QSS = _load_qss("template_dialog.qss")
"""Стили диалога редактирования шаблона."""

TEMPLATES_POPUP_QSS = _load_qss("templates_popup.qss")
"""Стили попапа шаблонов и переводчика."""

APP_PREFERENCES_DIALOG_QSS = _load_qss("app_preferences_dialog.qss")
"""Стили общего диалога настроек приложения."""

FIND_REPLACE_BAR_QSS = _load_qss("find_replace_bar.qss")
"""Стили панели поиска и замены в редакторе."""

PROMPT_BUILDER_DIALOG_QSS = _load_qss("prompt_builder_dialog.qss")
"""Стили модального диалога Prompt Builder."""

CHAT_HISTORY_DIALOG_QSS = _load_qss("chat_history_dialog.qss")
"""Стили модального окна истории чата"""

WHATS_NEW_DIALOG_QSS = _load_qss("whats_new_dialog.qss")
"""Стили окна «Что нового»."""
