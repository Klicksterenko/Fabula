"""Редактор сеттингов.

Виджет :class:`~rpformatter.features.settings.ui.settings_manager.manager_widget.SettingsManagerWidget`
собирает воедино три части:

- **Список сеттингов** слева с кнопками CRUD и URL чата по умолчанию.
- **Вкладки** справа: основное, персонажи, сюжет, warning, превью.
- **Таблицы** персонажей и заметок как отдельные секции
  (:class:`~rpformatter.features.settings.ui.settings_manager.lore_section.LoreSection`
  и :class:`~rpformatter.features.settings.ui.settings_manager.story_section.StorySection`).

Виджет умеет работать в двух режимах: как вкладка в
:class:`~rpformatter.features.settings.ui.dialogs.app_preferences_dialog.AppPreferencesDialog`
(``embedded=True``) и как отдельное окно в
:class:`~rpformatter.features.settings.ui.dialogs.settings_manager_dialog.SettingsManagerDialog`
(``embedded=False``). Разница — во внешних отступах и в наличии
подвала с кнопками.
"""

from .manager_widget import SettingsManagerWidget

__all__ = ["SettingsManagerWidget"]
