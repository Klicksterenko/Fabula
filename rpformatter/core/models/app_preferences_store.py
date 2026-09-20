"""Настройки приложения (UI, звук, редактор, DeepSeek)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from typing import Any

from PySide6.QtCore import QSettings

from rpformatter.core.typography import TypographyOptions


@dataclass
class AppPreferences:
    """Параметры интерфейса и поведения приложения."""

    ui_font_family: str = "Bahnschrift"
    font_pt_body: int = 14
    font_pt_small: int = 14
    font_pt_heading: int = 16
    font_pt_title: int = 18
    font_pt_editor: int = 25

    typing_sound_enabled: bool = True
    typing_sound_volume: float = 0.5
    typing_sound_path: str = "public/sounds/key_pressed.wav"

    default_warning_checked: bool = False
    auto_normalize_paragraphs: bool = True
    typography_on_build: bool = True
    typography: TypographyOptions = field(default_factory=TypographyOptions)

    deepseek_zoom: float = 1.25
    deepseek_font_size_px: int = 18

    def clamp(self) -> AppPreferences:
        """Нормализует значения в допустимых пределах."""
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

    def __init__(self, settings: QSettings | None = None) -> None:
        self._settings = settings or QSettings(self.ORG, self.APP)
        self._prefs = AppPreferences()
        self.load()

    @property
    def preferences(self) -> AppPreferences:
        return self._prefs

    def load(self) -> AppPreferences:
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
        if prefs is not None:
            self._prefs = prefs.clamp()
        else:
            self._prefs.clamp()
        self._settings.setValue(
            self.KEY,
            json.dumps(asdict(self._prefs), ensure_ascii=False),
        )

    def reset_to_defaults(self) -> AppPreferences:
        self._prefs = AppPreferences()
        return self._prefs
