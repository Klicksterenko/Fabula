"""Текущее состояние шрифтовых настроек.

Модуль хранит глобальные переменные, отражающие активный набор
пользовательских предпочтений. Они читаются :mod:`fonts` и :mod:`palette`
при построении шрифтов и QSS.

.. warning::
   Глобальное состояние — осознанный технический долг. Правильное
   решение — явный ``ThemeContext``, прокидываемый через виджеты,
   но на текущем этапе это потребовало бы изменить конструкторы
   десятков классов. Пока модуль остаётся единственной точкой,
   где мутируются шрифтовые параметры.
"""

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

# ---------------------------------------------------------------------------
# Глобальное состояние
# ---------------------------------------------------------------------------
# Значения инициализируются заводскими константами и переопределяются
# при первом вызове sync_font_constants().

UI_FONT_FAMILY = DEFAULT_UI_FONT_FAMILY
"""Семейство шрифта интерфейса, действующее прямо сейчас."""

FONT_PT_EDITOR = DEFAULT_FONT_PT_EDITOR
"""Размер шрифта редактора, действующий прямо сейчас."""

FONT_PT_BODY = DEFAULT_FONT_PT_BODY
"""Размер основного текста, действующий прямо сейчас."""

FONT_PT_SMALL = DEFAULT_FONT_PT_SMALL
"""Размер подписей и подсказок, действующий прямо сейчас."""

FONT_PT_HEADING = DEFAULT_FONT_PT_HEADING
"""Размер заголовков секций, действующий прямо сейчас."""

FONT_PT_TITLE = DEFAULT_FONT_PT_TITLE
"""Размер заголовков окон, действующий прямо сейчас."""

_active_preferences: AppPreferences | None = None
"""Последний сохранённый снимок предпочтений. ``None`` до первого sync."""


def sync_font_constants(prefs: AppPreferences) -> None:
    """Синхронизирует модульные константы с настройками.

    Args:
        prefs: Снимок пользовательских предпочтений. Значения должны
            быть предварительно нормализованы через
            :meth:`AppPreferences.clamp` — функция не валидирует их
            повторно.
    """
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
    """Возвращает активный снимок предпочтений.

    Если :func:`sync_font_constants` ещё не вызывалась, возвращает
    экземпляр :class:`AppPreferences` со значениями по умолчанию —
    это позволяет модулям безопасно читать настройки до инициализации UI.
    """
    return _active_preferences or AppPreferences()