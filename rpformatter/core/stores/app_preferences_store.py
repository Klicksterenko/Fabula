"""Настройки приложения: UI, звук, редактор, DeepSeek.

Модуль содержит два публичных объекта:

- :class:`AppPreferences` — dataclass с полным набором настроек.
- :class:`AppPreferencesStore` — загрузка и сохранение в ``QSettings``.

Формат хранения — JSON-строка под одним ключом ``app_preferences``.
Это позволяет добавлять новые поля без миграций: ``load`` игнорирует
неизвестные ключи, а ``save`` пишет полный снимок.

Отдельно от настроек приложения живут настройки **сеттингов**
(:class:`~rpformatter.core.stores.SettingsPromptsStore`) — у них своя
схема и файл на диске.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from typing import Any

from PySide6.QtCore import QSettings

from rpformatter.core.typography import TypographyOptions


@dataclass
class AppPreferences:
    """Полный набор настроек приложения.

    Разбит на четыре смысловые группы:

    - **Шрифты интерфейса** (``ui_font_family``, ``font_pt_*``) — размеры
      в пунктах, применяются ко всем виджетам.
    - **Звук печати** (``typing_sound_*``) — воспроизведение при вводе
      в редакторе.
    - **Редактор** (``default_warning_checked``, ``auto_normalize_paragraphs``,
      ``typography_on_build``, ``typography``) — поведение при сборке
      текста и значения по умолчанию для чекбоксов.
    - **DeepSeek** (``deepseek_zoom``, ``deepseek_font_size_px``) —
      параметры встроенного WebView.

    Все значения должны быть нормализованы через :meth:`clamp` перед
    сохранением или применением.
    """

    # --- Шрифты интерфейса ---
    ui_font_family: str = "Bahnschrift"
    font_pt_body: int = 14
    font_pt_small: int = 14
    font_pt_heading: int = 16
    font_pt_title: int = 18
    font_pt_editor: int = 25

    # --- Звук печати ---
    typing_sound_enabled: bool = True
    typing_sound_volume: float = 0.5
    typing_sound_path: str = "public/sounds/key_pressed.wav"

    # --- Редактор ---
    default_warning_checked: bool = False
    auto_normalize_paragraphs: bool = True
    typography_on_build: bool = True
    typography: TypographyOptions = field(default_factory=TypographyOptions)

    # --- DeepSeek WebView ---
    deepseek_zoom: float = 1.25
    deepseek_font_size_px: int = 18

    def clamp(self) -> AppPreferences:
        """Приводит все числовые поля в допустимые диапазоны.

        Мутирует объект на месте и возвращает его же — чтобы удобно
        было писать ``prefs = prefs.clamp()``.

        Границы:

        - Размеры шрифтов: 8–32 pt, редактор — 10–48 pt.
        - Громкость звука: 0.0–1.0.
        - Зум DeepSeek: 0.5–3.0.
        - Размер шрифта DeepSeek: 10–32 px.
        - Пустое семейство шрифта заменяется на ``"Bahnschrift"``.

        Returns:
            Тот же экземпляр после нормализации.
        """
        self.font_pt_body = max(8, min(32, int(self.font_pt_body)))
        self.font_pt_small = max(8, min(32, int(self.font_pt_small)))
        self.font_pt_heading = max(8, min(32, int(self.font_pt_heading)))
        self.font_pt_title = max(8, min(32, int(self.font_pt_title)))
        self.font_pt_editor = max(10, min(48, int(self.font_pt_editor)))
        self.typing_sound_volume = max(0.0, min(1.0, float(self.typing_sound_volume)))
        self.deepseek_zoom = max(0.5, min(3.0, float(self.deepseek_zoom)))
        self.deepseek_font_size_px = max(10, min(32, int(self.deepseek_font_size_px)))
        if not self.ui_font_family.strip():
            self.ui_font_family = "Bahnschrift"
        return self


class AppPreferencesStore:
    """Чтение и запись :class:`AppPreferences` в ``QSettings``.

    Хранит снимок настроек в памяти (``self._prefs``) и синхронизирует
    его с диском при загрузке и сохранении. Все публичные обращения
    к текущему снимку — через свойство :attr:`preferences`.

    Формат — JSON-строка, а не словарь ``QSettings``. Так проще
    версионировать и отлаживать: содержимое можно посмотреть как текст
    в реестре или файле.
    """

    ORG = "RPFormatter"
    APP = "App"
    KEY = "app_preferences"

    FONT_FAMILIES = (
        "Bahnschrift",
        "Segoe UI",
        "Consolas",
        "Cascadia Mono",
        "Arial",
        "Times New Roman",
    )
    """Список семейств шрифта для выпадающего списка в настройках."""

    def __init__(self, settings: QSettings | None = None) -> None:
        """Загружает настройки из ``QSettings``.

        Args:
            settings: Опциональный экземпляр ``QSettings``. Если не передан —
                создаётся со стандартными ``ORG`` и ``APP``. Внешний
                ``QSettings`` нужен для тестов или изоляции окружения.
        """
        self._settings = settings or QSettings(self.ORG, self.APP)
        self._prefs = AppPreferences()
        self.load()

    @property
    def preferences(self) -> AppPreferences:
        """Текущий снимок настроек. Прямая мутация допустима, но требует
        последующего вызова :meth:`save`, иначе изменения не сохранятся."""
        return self._prefs

    def load(self) -> AppPreferences:
        """Читает настройки из ``QSettings`` в память.

        Устойчив к повреждённым данным: если ключ содержит невалидный
        JSON или не-dict, отсутствующие поля берутся из ``AppPreferences``
        по умолчанию. Неизвестные ключи игнорируются.

        Returns:
            Загруженный и нормализованный снимок.
        """
        raw = self._settings.value(self.KEY)
        data: dict[str, Any] = {}
        if isinstance(raw, str) and raw.strip():
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    data = parsed
            except json.JSONDecodeError:
                pass
        elif isinstance(raw, dict):
            data = raw

        allowed = {f.name for f in fields(AppPreferences)} - {"typography"}
        for key, value in data.items():
            if key == "typography" and isinstance(value, dict):
                self._prefs.typography = TypographyOptions.from_dict(value)
            elif key in allowed:
                setattr(self._prefs, key, value)
        self._prefs.clamp()
        return self._prefs

    def save(self, prefs: AppPreferences | None = None) -> None:
        """Сохраняет настройки в ``QSettings``.

        Args:
            prefs: Снимок для сохранения. Если не передан — сохраняется
                текущий снимок из памяти. Перед записью вызывается
                :meth:`AppPreferences.clamp`.
        """
        if prefs is not None:
            self._prefs = prefs.clamp()
        else:
            self._prefs.clamp()
        self._settings.setValue(
            self.KEY,
            json.dumps(asdict(self._prefs), ensure_ascii=False),
        )

    def reset_to_defaults(self) -> AppPreferences:
        """Сбрасывает настройки в памяти к значениям по умолчанию.

        .. warning::
            Не пишет на диск. Изменения вступят в силу только после
            явного вызова :meth:`save`.

        Returns:
            Свежий снимок ``AppPreferences`` со значениями по умолчанию.
        """
        self._prefs = AppPreferences()
        return self._prefs