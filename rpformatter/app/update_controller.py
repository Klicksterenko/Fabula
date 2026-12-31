"""Связка обновлений с интерфейсом: фоновый поток, вопрос, запуск установщика."""

from __future__ import annotations

import subprocess
import sys
import threading

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtWidgets import QMessageBox, QWidget

from rpformatter import __version__
from rpformatter.core import updates
from rpformatter.features.whats_new.ui.dialog import WhatsNewDialog

_SEEN_KEY = "whats_new/seen_version"


class UpdateController(QObject):
    """Проверяет обновления при старте, не блокируя окно."""

    _found = Signal(object)
    _downloaded = Signal(object)
    _failed = Signal(str)
    _notes = Signal(object)

    def __init__(self, window: QWidget) -> None:
        super().__init__(window)
        self._window = window
        self._found.connect(self._ask)
        self._downloaded.connect(self._install)
        self._failed.connect(self._report)
        self._notes.connect(self._show_notes)
        self._settings = QSettings("RPFormatter", "App")

    def check(self) -> None:
        """Запускает проверку. В режиме разработки ничего не делает."""
        if getattr(sys, "frozen", False):
            threading.Thread(target=self._check_worker, daemon=True).start()
            seen = str(self._settings.value(_SEEN_KEY, "") or "")
            if seen != __version__:
                threading.Thread(
                    target=self._notes_worker, args=(seen,), daemon=True
                ).start()

    def _notes_worker(self, seen: str) -> None:
        try:
            # без отметки о прошлой версии берём только текущий релиз
            notes = updates.fetch_notes(seen or "0.0.0", __version__)
            if not seen:
                notes = [n for n in notes if n.version == __version__]
        except Exception as exc:  # нет сети: покажем в следующий раз
            print(f"[WhatsNew] не удалось получить описание: {exc}")
            return
        self._notes.emit(notes)

    def _show_notes(self, notes: list) -> None:
        if notes:
            WhatsNewDialog(notes, self._window).exec()
        self._settings.setValue(_SEEN_KEY, __version__)

    def _check_worker(self) -> None:
        try:
            release = updates.find_update(__version__)
        except Exception as exc:  # нет сети: не мешаем работе
            print(f"[Update] проверка не удалась: {exc}")
            return
        if release:
            self._found.emit(release)

    def _download_worker(self, release: updates.Release) -> None:
        try:
            self._downloaded.emit(updates.download(release))
        except Exception as exc:
            self._failed.emit(str(exc))

    def _ask(self, release: updates.Release) -> None:
        answer = QMessageBox.question(
            self._window,
            "Обновление Fabula",
            f"Доступна версия {release.version} (у вас {__version__}).\n"
            "Скачать и установить? Когда загрузка закончится, "
            "приложение перезапустится.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            threading.Thread(
                target=self._download_worker, args=(release,), daemon=True
            ).start()

    def _install(self, installer) -> None:
        try:
            subprocess.Popen(
                [str(installer), "/SILENT", "/NORESTART", "/CLOSEAPPLICATIONS"]
            )
        except OSError as exc:
            self._report(str(exc))
            return
        self._window.close()  # closeEvent сохранит данные и погасит Java

    def _report(self, message: str) -> None:
        QMessageBox.warning(self._window, "Обновление не установлено", message)
