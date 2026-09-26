"""Базовый класс для вкладок панели настроек.

Определяет контракт между вкладками и
:class:`~rpformatter.features.settings.ui.dialogs.app_preferences_dialog.AppPreferencesDialog`:
вкладка умеет загрузить своё состояние из снимка настроек и записать
обратно в общий словарь. Всё остальное — дело наследников.

Контракт минимальный, потому что у вкладок разная структура: одни
работают с формой, другие — с таблицей, третьи — со списком чекбоксов.
Общий интерфейс позволяет диалогу единообразно вызывать
:meth:`load_from` и :meth:`collect_into`, не зная деталей конкретной
вкладки.
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from rpformatter.core.stores.app_preferences_store import AppPreferences


class PreferencesTab(QWidget):
    """Общий предок вкладок в :class:`AppPreferencesDialog`.

    Наследники обязаны реализовать два метода:

    - :meth:`load_from` — прочитать поля из снимка настроек и
      разложить по виджетам.
    - :meth:`collect_into` — собрать текущее состояние виджетов и
      записать в словарь, из которого диалог построит новый снимок.

    Родительский класс сам ничего не делает: методы поднимают
    :class:`NotImplementedError`, если их забыли переопределить.
    Такое явное падение лучше молчаливого игнорирования — легче
    заметить забытую реализацию.

    Наследники дополнительно эмитят сигнал ``changed`` при любом
    изменении поля. Сигнал подписывается в диалоге на
    :meth:`AppPreferencesDialog._mark_prefs_dirty`, чтобы отслеживать
    несохранённые изменения.
    """

    def load_from(self, prefs: AppPreferences) -> None:
        """Загружает значения из снимка настроек в виджеты вкладки.

        Args:
            prefs: Снимок настроек. Вкладка читает только свои поля
                и игнорирует остальные.

        Raises:
            NotImplementedError: Если наследник не переопределил метод.
        """
        raise NotImplementedError

    def collect_into(self, data: dict) -> None:
        """Записывает текущее состояние виджетов в общий словарь.

        Диалог собирает данные со всех вкладок в один словарь и
        конструирует из него
        :class:`~rpformatter.core.stores.app_preferences_store.AppPreferences`.
        Вкладка пишет только свои ключи, не трогая чужие.

        Args:
            data: Словарь для записи. Изменяется на месте.

        Raises:
            NotImplementedError: Если наследник не переопределил метод.
        """
        raise NotImplementedError
