import html
import sys
from pathlib import Path

from PySide6.QtGui import QFont, QPalette, QColor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QGroupBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QWidget,
)

from rpformatter.core.models.app_preferences_store import AppPreferences

ACCENT_COLOR = QColor("#1976d2")
LIGHT_TEXT = QColor("#f5f5f5")

# Bahnschrift визуально мельче Segoe UI — размеры в pt, не в px.
UI_FONT_FAMILY = "Bahnschrift"
FONT_PT_EDITOR = 25
FONT_PT_BODY = 14
FONT_PT_SMALL = 14
FONT_PT_HEADING = 16
FONT_PT_TITLE = 18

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
    if _active_preferences is not None:
        return _active_preferences
    return AppPreferences()


def ui_font(point_size: int, *, bold: bool = False) -> QFont:
    font = QFont(UI_FONT_FAMILY, point_size)
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return font


def app_font() -> QFont:
    return ui_font(FONT_PT_BODY)


def apply_panel_ui_fonts(root: QWidget) -> None:
    """Единый крупный шрифт для диалогов и боковых панелей."""
    body = ui_font(FONT_PT_BODY)
    small = ui_font(FONT_PT_SMALL)
    heading = ui_font(FONT_PT_HEADING, bold=True)
    title = ui_font(FONT_PT_TITLE, bold=True)

    for label in root.findChildren(QLabel):
        name = label.objectName()
        if name == "DialogTitle":
            label.setFont(title)
        elif name in ("SectionTitle", "rp_sidebar_section", "character_name"):
            label.setFont(heading)
        elif name in ("FieldHint", "DialogSubtitle", "CharCounter"):
            label.setFont(small)
        else:
            label.setFont(body)

    for widget in root.findChildren(QListWidget):
        widget.setFont(body)
    for widget_type in (QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QPushButton):
        for widget in root.findChildren(widget_type):
            widget.setFont(body)
    for widget in root.findChildren(QGroupBox):
        widget.setFont(heading)


def _load_qss(filename: str) -> str:
    """Загружает стиль из папки styles/ (dev) или из корня ресурсов (exe)."""
    # Определяем базовую директорию ресурсов
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        base_dir = Path(sys._MEIPASS)          # временная папка PyInstaller
    else:
        base_dir = Path(__file__).parent       # разработка: rpformatter/gui/

    # Возможные пути: styles/имя_файла или имя_файла в корне
    candidates = [
        base_dir / "styles" / filename,
        base_dir / filename,
    ]
    for path in candidates:
        if path.exists():
            try:
                return path.read_text(encoding="utf-8").strip()
            except Exception as e:
                return f"/* Ошибка загрузки {filename} из {path}: {e} */"
    return f"/* Не найден {filename} в {candidates} */"


def build_fonts_qss(prefs: AppPreferences | None = None) -> str:
    """Генерирует QSS с размерами шрифтов из настроек."""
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


def apply_dark_theme(app, prefs: AppPreferences | None = None):
    """Применяет базовую тёмную тему"""
    if prefs is not None:
        sync_font_constants(prefs)

    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#090909"))
    palette.setColor(QPalette.WindowText, LIGHT_TEXT)
    palette.setColor(QPalette.Base, QColor("#1e1e1e"))
    palette.setColor(QPalette.AlternateBase, QColor("#252525"))
    palette.setColor(QPalette.Text, LIGHT_TEXT)
    palette.setColor(QPalette.Button, QColor("#1f2933"))
    palette.setColor(QPalette.ButtonText, LIGHT_TEXT)
    palette.setColor(QPalette.Highlight, ACCENT_COLOR)
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))

    disabled = QColor("#888888")
    palette.setColor(QPalette.Disabled, QPalette.Text, disabled)
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, disabled)

    app.setPalette(palette)
    app.setFont(app_font())

    # Глобальные стили (+ компенсация Bahnschrift)
    app.setStyleSheet(_load_qss("base.qss") + "\n" + build_fonts_qss())


def apply_preferences_to_app(app: QApplication, prefs: AppPreferences) -> None:
    """Переприменяет шрифты и глобальные стили после изменения настроек."""
    sync_font_constants(prefs.clamp())
    app.setFont(app_font())
    app.setStyleSheet(_load_qss("base.qss") + "\n" + build_fonts_qss())


# ==================== Стили по файлам ====================

EDITOR_QSS = _load_qss("editor.qss")
CHARACTERS_QSS = _load_qss("characters.qss")
NOTES_QSS = _load_qss("notes.qss")
CHAT_QSS = _load_qss("chat.qss")
SPLITTER_QSS = _load_qss("splitter.qss")
CURRENT_CHARACTER_INFO_QSS = _load_qss("current_character_info.qss")
NOTES_POPUP_QSS = _load_qss("notes_popup.qss")
CHARACTER_EDITOR_DIALOG_QSS = _load_qss("character_editor_dialog.qss")
ITEM_EDITOR_DIALOG_QSS = _load_qss("item_editor_dialog.qss")
HISTORY_DIALOG_QSS = _load_qss("history_dialog.qss")
TEMPLATE_DIALOG_QSS = _load_qss("template_dialog.qss")
TEMPLATES_POPUP_QSS = _load_qss("templates_popup.qss")
SETTINGS_DIALOG_QSS = _load_qss("settings_dialog.qss")
APP_PREFERENCES_DIALOG_QSS = _load_qss("app_preferences_dialog.qss")
FIND_REPLACE_BAR_QSS = _load_qss("find_replace_bar.qss")


def format_action_tooltip(
    title: str,
    shortcut: str,
    description: str = "",
) -> str:
    """
    HTML для setToolTip: заголовок, акцент на сочетании клавиш, пояснение.
    """
    title_e = html.escape(title)
    sc_e = html.escape(shortcut)
    desc_e = html.escape(description) if description else ""
    desc_block = (
        f"<p style='margin:10px 0 0 0;padding:0;color:#9ca3af;font-size:13px;"
        f"line-height:1.45'>{desc_e}</p>"
        if description
        else ""
    )
    return (
        "<html><head/><body style='margin:0;padding:2px 4px;color:#e5e7eb'>"
        f"<p style='margin:0 0 8px 0;padding:0;font-weight:600;font-size:16px;"
        f"line-height:1.25;color:#f5f5f5'>{title_e}</p>"
        "<p style='margin:0 0 8px 0;padding:0;color:#6b7280;font-size:11px;"
        "letter-spacing:0.35px'>Сочетание клавиш</p>"
        "<p style='margin:0;padding:12px 16px;background-color:#121212;border-radius:6px;"
        "border:1px solid #2c2c2c;font-family:Consolas,Cascadia Mono,monospace;"
        "font-size:14px;line-height:1.35;color:#d1d5db;font-weight:500'>"
        f"{sc_e}</p>"
        f"{desc_block}"
        "</body></html>"
    )