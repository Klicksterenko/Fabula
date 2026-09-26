"""Вкладки настроек приложения.

Каждая вкладка — самодостаточный виджет с одним и тем же контрактом
(см. :class:`~rpformatter.features.settings.ui.preferences.base.PreferencesTab`):
умеет загрузить своё состояние из
:class:`~rpformatter.core.stores.app_preferences_store.AppPreferences`
и записать обратно. Шесть вкладок покрывают разные группы настроек:

- :class:`~rpformatter.features.settings.ui.preferences.appearance_tab.AppearanceTab`
  — шрифты интерфейса.
- :class:`~rpformatter.features.settings.ui.preferences.sound_tab.SoundTab`
  — звук нажатий.
- :class:`~rpformatter.features.settings.ui.preferences.editor_tab.EditorTab`
  — поведение редактора.
- :class:`~rpformatter.features.settings.ui.preferences.typography_tab.TypographyTab`
  — правила типографики.
- :class:`~rpformatter.features.settings.ui.preferences.deepseek_tab.DeepSeekTab`
  — параметры встроенного WebView.
- :class:`~rpformatter.features.settings.ui.preferences.shortcuts_tab.ShortcutsTab`
  — справочник горячих клавиш.

Вкладки собираются в :class:`~rpformatter.features.settings.ui.dialogs.app_preferences_dialog.AppPreferencesDialog`
и не используются поодиночке.
"""

from .appearance_tab import AppearanceTab
from .deepseek_tab import DeepSeekTab
from .editor_tab import EditorTab
from .shortcuts_tab import ShortcutsTab
from .sound_tab import SoundTab
from .typography_tab import TypographyTab

__all__ = [
    "AppearanceTab",
    "DeepSeekTab",
    "EditorTab",
    "ShortcutsTab",
    "SoundTab",
    "TypographyTab",
]
