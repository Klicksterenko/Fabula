"""Точка входа: запуск приложения Role Play Formatter."""
import os
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QStandardPaths
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from rpformatter.app.window import RPFormatterWindow
from rpformatter.app.theme import apply_dark_theme
from rpformatter.core.stores.app_preferences_store import AppPreferencesStore


def resource_path(relative_path: str) -> Path:
    """Возвращает абсолютный путь к ресурсу, работая и в dev, и в exe."""
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        base = Path(sys._MEIPASS)
    else:
        base = Path(__file__).parent
    return base / relative_path


if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Пытаемся загрузить иконку из public (dev) или из корня (exe)
    ico_path = resource_path("public/theater.ico")
    if not ico_path.exists():
        ico_path = resource_path("theater.ico")
    if ico_path.exists():
        app.setWindowIcon(QIcon(str(ico_path)))
    else:
        print(f"Иконка не найдена: {ico_path}")

    QCoreApplication.setOrganizationName("Fabula")
    QCoreApplication.setApplicationName("Fabula")

    prefs_store = AppPreferencesStore()
    apply_dark_theme(app, prefs_store.preferences)
    window = RPFormatterWindow(prefs_store=prefs_store)
    window.show()
    sys.exit(app.exec())
