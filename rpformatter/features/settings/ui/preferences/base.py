from __future__ import annotations

from PySide6.QtWidgets import QWidget

from rpformatter.core.stores.app_preferences_store import AppPreferences


class PreferencesTab(QWidget):
    """Общий предок вкладок в AppPreferencesDialog.

    Наследники реализуют load_from(prefs) и collect_into(prefs_dict),
    где prefs_dict — словарь полей AppPreferences, куда надо записать свои.
    """

    def load_from(self, prefs: AppPreferences) -> None:
        raise NotImplementedError

    def collect_into(self, data: dict) -> None:
        raise NotImplementedError
