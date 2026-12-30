"""Точка входа: запуск приложения Role Play Formatter."""
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QIcon, QFontDatabase
from PySide6.QtWidgets import QApplication

from rpformatter.app.window import RPFormatterWindow
from rpformatter.app.theme import apply_dark_theme
from rpformatter.core.stores.app_preferences_store import AppPreferencesStore
from rpformatter.app.update_controller import UpdateController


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

    # Пытаемся загрузить шрифт из public (dev) или из корня (exe)
    font_path = resource_path("public/fonts/Ysabeau-Regular.ttf")
    if not font_path.exists():
        font_path = resource_path("theater.ico")
    if font_path.exists():
        font_id = QFontDatabase.addApplicationFont(str(font_path))
        if font_id != -1:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                print(f"Шрифт загружен: {families[0]}")
    else:
        print(f"Иконка не найдена: {font_path}")

    QCoreApplication.setOrganizationName("Fabula")
    QCoreApplication.setApplicationName("Fabula")

    prefs_store = AppPreferencesStore()
    apply_dark_theme(app, prefs_store.preferences)
    window = RPFormatterWindow(prefs_store=prefs_store)
    window.show()
    UpdateController(window).check()
    sys.exit(app.exec())
