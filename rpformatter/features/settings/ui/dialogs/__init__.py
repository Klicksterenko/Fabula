"""Диалоги фичи настроек.

Публичный API — четыре диалога:

- :class:`~rpformatter.features.settings.ui.dialogs.app_preferences_dialog.AppPreferencesDialog`
  — единая панель настроек приложения с вкладками (внешний вид, звук,
  редактор, типографика, DeepSeek, горячие клавиши, сеттинги).
- :class:`~rpformatter.features.settings.ui.dialogs.lore_character_dialog.LoreCharacterDialog`
  — карточка персонажа лорбука.
- :class:`~rpformatter.features.settings.ui.dialogs.story_note_dialog.StoryNoteDialog`
  — сюжетная заметка сеттинга.

Первый диалог встраивает остальные как вкладки, но они же
используются и самостоятельно — :class:`LoreCharacterDialog` и
:class:`StoryNoteDialog` открываются из
:class:`~rpformatter.features.settings.ui.settings_manager.manager_widget.SettingsManagerWidget`,
который в свою очередь встраивается в :class:`AppPreferencesDialog`.
"""

from .app_preferences_dialog import AppPreferencesDialog
from .lore_character_dialog import LoreCharacterDialog
from .story_note_dialog import StoryNoteDialog

__all__ = [
    "AppPreferencesDialog",
    "LoreCharacterDialog",
    "StoryNoteDialog",
]
