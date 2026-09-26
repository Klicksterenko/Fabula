"""Палитра, глобальные QSS и применение настроек к приложению.

Модуль содержит единственную точку входа, меняющую состояние
:class:`QApplication`: палитру, шрифт и глобальную таблицу стилей.
Все остальные модули читают ``EDITOR_QSS`` и другие QSS-константы
напрямую из :mod:`qss`; сюда обращаются только при старте и после
смены пользовательских настроек.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from rpformatter.core.stores.app_preferences_store import AppPreferences

from .constants import ACCENT_COLOR, LIGHT_TEXT
from .fonts import app_font
from .preferences import active_preferences, sync_font_constants
from .qss import _load_qss


def build_fonts_qss(prefs: AppPreferences | None = None) -> str:
    """Формирует QSS с динамическими размерами шрифтов.

    Результат дописывается к ``base.qss`` при установке глобальных стилей.
    Содержит только правила, зависящие от пользовательских настроек;
    всё остальное оформление — в ``base.qss``.

    Args:
        prefs: Снимок настроек. Если ``None``, используется текущее
            активное состояние через :func:`active_preferences`.

    Returns:
        Готовая строка QSS.
    """
    p = prefs or active_preferences()
    return f"""
/* Динамические размеры шрифтов */

QWidget {{
    font-size: {p.font_pt_body}pt;
}}

QComboBox {{
    font-size: {p.font_pt_body}pt;
}}

QToolTip {{
    font-size: {p.font_pt_small}pt;
}}

QTextEdit#rp_output {{
    font-size: {p.font_pt_editor}pt;
}}
""".strip()


def apply_dark_theme(
    app: QApplication,
    prefs: AppPreferences | None = None,
) -> None:
    """Применяет базовую тёмную тему к приложению.

    Устанавливает стиль ``Fusion``, тёмную палитру и собирает глобальный
    QSS из ``base.qss`` и динамической части :func:`build_fonts_qss`.

    Args:
        app: Экземпляр приложения. Должен существовать до первого окна.
        prefs: Если передан — синхронизирует модульные константы шрифтов
            перед применением стилей. Обычно передаётся при старте,
            когда настройки уже загружены из хранилища.
    """
    if prefs is not None:
        sync_font_constants(prefs)

    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#090909"))
    palette.setColor(QPalette.ColorRole.WindowText, LIGHT_TEXT)
    palette.setColor(QPalette.ColorRole.Base, QColor("#1e1e1e"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#252525"))
    palette.setColor(QPalette.ColorRole.Text, LIGHT_TEXT)
    palette.setColor(QPalette.ColorRole.Button, QColor("#1f2933"))
    palette.setColor(QPalette.ColorRole.ButtonText, LIGHT_TEXT)
    palette.setColor(QPalette.ColorRole.Highlight, ACCENT_COLOR)
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))

    disabled = QColor("#888888")
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, disabled)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, disabled)

    app.setPalette(palette)
    app.setFont(app_font())
    app.setStyleSheet(_load_qss("base.qss") + "\n" + build_fonts_qss())


def apply_preferences_to_app(
    app: QApplication,
    prefs: AppPreferences,
) -> None:
    """Переприменяет шрифты и глобальные стили после смены настроек.

    Отличие от :func:`apply_dark_theme` — палитра и стиль ``Fusion`` уже
    установлены, повторно их выставлять не нужно. Функция обновляет
    только шрифт приложения и глобальный QSS.

    Args:
        app: Экземпляр приложения.
        prefs: Новый снимок настроек. Внутри нормализуется через
            :meth:`AppPreferences.clamp`.
    """
    sync_font_constants(prefs.clamp())
    app.setFont(app_font())
    app.setStyleSheet(_load_qss("base.qss") + "\n" + build_fonts_qss())