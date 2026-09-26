"""Слой персистентности Fabula.

Все хранилища собраны в одном пакете, потому что их делят между собой
несколько фич. Модули фич импортируют сторы напрямую из ``core.stores``,
не зная о деталях хранения.

Реэкспорт ниже — публичный API слоя. Внутренние детали (формат JSON,
схема QSettings, миграции) остаются в конкретных модулях и не должны
использоваться снаружи.
"""

from .app_preferences_store import AppPreferences, AppPreferencesStore
from .build_history_store import BuildHistoryStore
from .characters_store import CharactersStore
from .settings_prompts_store import LoreCharacter, SettingEntry, SettingsPromptsStore, StoryNote
from .tab_drafts_store import TabDraft, TabDraftsStore
from .templates_store import TemplatesStore

__all__ = [
    "AppPreferences",
    "AppPreferencesStore",
    "BuildHistoryStore",
    "CharactersStore",
    "LoreCharacter",
    "SettingEntry",
    "SettingsPromptsStore",
    "StoryNote",
    "TabDraft",
    "TabDraftsStore",
    "TemplatesStore",
]