"""Звук нажатий клавиш при вводе текста.

Модуль — тонкая обёртка над :class:`~PySide6.QtMultimedia.QSoundEffect`
с управлением громкостью, включением и заменой файла на лету.
Используется виджетом
:class:`~rpformatter.features.editor.ui.widgets.smart_text_edit.editor.SmartTextEdit`
для озвучивания ввода.

Звук воспроизводится не на каждое событие, а на определённые действия:
обычный ввод, Enter, Delete, вставку из буфера, обработку автопар.
За это отвечает сам редактор — менеджер только проигрывает файл
по запросу :meth:`TypingSoundManager.play`.

Файл хранится в ``public/sounds/key_pressed.wav``. Если файл не
найден, воспроизведение молча отключается: пользователь не увидит
ошибки, просто не услышит звук. Это сознательно — отсутствие
звукового файла не должно ломать работу редактора.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QSoundEffect


class TypingSoundManager(QObject):
    """Звук нажатий клавиш. Один :class:`QSoundEffect` на редактор.

    Менеджер одноразовый на редактор: если открыто несколько вкладок,
    у каждой свой экземпляр. Это позволяет настраивать звук и громкость
    отдельно для каждой вкладки (хотя на практике все вкладки получают
    одинаковые настройки через
    :meth:`~rpformatter.features.editor.ui.tabs.tab_manager.TabManager.apply_preferences`).
    """

    _DEFAULT_VOLUME = 0.5
    _DEFAULT_FILE = "public/sounds/key_pressed.wav"

    def __init__(self, parent: QObject | None = None) -> None:
        """Создаёт менеджер и загружает звук по умолчанию.

        Громкость устанавливается в 0.5 сразу при инициализации;
        заменить её можно через :meth:`set_volume`.

        Args:
            parent: Qt-родитель. Обычно редактор.
        """
        super().__init__(parent)
        self._enabled = True
        self._effect = QSoundEffect(self)
        self._effect.setVolume(self._DEFAULT_VOLUME)
        self._apply_source(self._DEFAULT_FILE)

    def _apply_source(self, path: str) -> None:
        """Загружает звуковой файл.

        Проверяет, что файл существует. Если нет — печатает сообщение
        в stdout и оставляет прежний источник: старый звук продолжит
        играть до следующего удачного обновления. Это лучше, чем
        установить пустой источник и полностью отключить озвучку.

        Args:
            path: Путь к WAV-файлу.
        """
        p = Path(path)
        if not p.is_file():
            print(f"Sound file not found: {path}")
            return
        self._effect.setSource(QUrl.fromLocalFile(str(p)))

    def set_enabled(self, enabled: bool) -> None:
        """Включает или выключает воспроизведение звука.

        Отключение не останавливает уже играющий звук — он доиграет
        до конца. Следующие вызовы :meth:`play` будут игнорироваться.

        Args:
            enabled: ``True``, чтобы включить звук.
        """
        self._enabled = enabled

    def is_enabled(self) -> bool:
        """Возвращает ``True``, если звук включён."""
        return self._enabled

    def set_file(self, path: str) -> None:
        """Меняет звуковой файл.

        Если файла нет — источник не меняется, звук остаётся прежним.
        См. :meth:`_apply_source`.

        Args:
            path: Путь к WAV-файлу.
        """
        self._apply_source(path)

    def set_volume(self, volume: float) -> None:
        """Устанавливает громкость.

        Значение обрезается до диапазона ``[0.0, 1.0]``.

        Args:
            volume: Громкость от 0.0 (тишина) до 1.0 (максимум).
        """
        self._effect.setVolume(max(0.0, min(1.0, volume)))

    def play(self) -> None:
        """Проигрывает звук нажатия.

        Прерывает предыдущий звук, если он ещё играет: при быстром
        наборе звуки накладываются друг на друга и получается шум.
        Воспроизведение пропускается, если звук выключен или
        источник не загрузился (файла нет).
        """
        if not self._enabled or not self._effect.isLoaded():
            return
        self._effect.stop()
        self._effect.play()
