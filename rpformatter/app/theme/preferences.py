from __future__ import annotations

from rpformatter.core.stores.app_preferences_store import AppPreferences
from .constants import (
    DEFAULT_FONT_PT_BODY,
    DEFAULT_FONT_PT_EDITOR,
    DEFAULT_FONT_PT_HEADING,
    DEFAULT_FONT_PT_SMALL,
    DEFAULT_FONT_PT_TITLE,
    DEFAULT_UI_FONT_FAMILY,
)

# Глобальное состояние шрифтов. Техдолг: аккуратно мигрировать на явный
# ThemeContext, прокидываемый через виджеты, но на текущем этапе это
# слишком инвазивно.
UI_FONT_FAMILY = DEFAULT_UI_FONT_FAMILY
FONT_PT_EDITOR = DEFAULT_FONT_PT_EDITOR
FONT_PT_BODY = DEFAULT_FONT_PT_BODY
FONT_PT_SMALL = DEFAULT_FONT_PT_SMALL
FONT_PT_HEADING = DEFAULT_FONT_PT_HEADING
FONT_PT_TITLE = DEFAULT_FONT_PT_TITLE
_active_preferences: AppPreferences | None = None


def sync_font_constants(prefs: AppPreferences) -> None:
    """Обновляет модульные константы шрифтов из настроек."""
    global UI_FONT_FAMILY, FONT_PT_EDITOR, FONT_PT_BODY, FONT_PT_SMALL
    global FONT_PT_HEADING, FONT_PT_TITLE, _active_preferences

    UI_FONT_FAMILY = prefs.ui_font_family
    FONT_PT_EDITOR = prefs.font_pt_editor
    FONT_PT_BODY = prefs.font_pt_body
    FONT_PT_SMALL = prefs.font_pt_small
    FONT_PT_HEADING = prefs.font_pt_heading
    FONT_PT_TITLE = prefs.font_pt_title
    _active_preferences = prefs


def active_preferences() -> AppPreferences:
    return _active_preferences or AppPreferences()
