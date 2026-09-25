from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QSoundEffect


class TypingSoundManager(QObject):
    """Звук нажатий клавиш. Один QSoundEffect на редактор."""

    _DEFAULT_VOLUME = 0.5
    _DEFAULT_FILE = "public/sounds/key_pressed.wav"

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._enabled = True
        self._effect = QSoundEffect(self)
        self._effect.setVolume(self._DEFAULT_VOLUME)
        self._apply_source(self._DEFAULT_FILE)

    def _apply_source(self, path: str) -> None:
        p = Path(path)
        if not p.is_file():
            print(f"Sound file not found: {path}")
            return
        self._effect.setSource(QUrl.fromLocalFile(str(p)))

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled

    def is_enabled(self) -> bool:
        return self._enabled

    def set_file(self, path: str) -> None:
        self._apply_source(path)

    def set_volume(self, volume: float) -> None:
        self._effect.setVolume(max(0.0, min(1.0, volume)))

    def play(self) -> None:
        if not self._enabled or not self._effect.isLoaded():
            return
        self._effect.stop()
        self._effect.play()
