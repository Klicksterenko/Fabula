"""Управление проверкой грамматики через LanguageTool.

Модуль — сервисный слой фичи editor: использует Qt (сигналы, пул
потоков), но не виджеты. Отвечает за весь цикл проверки текста:

1. **Ленивая инициализация движка.** LanguageTool при создании
   поднимает Java-процесс и парсит словари — это занимает несколько
   секунд. Если делать это при старте приложения, окно открывается
   с задержкой. Поэтому движок инициализируется при первой проверке,
   а сама проверка идёт в фоновом потоке через :class:`QThreadPool`.

2. **Единый экземпляр движка.** Движок LanguageTool (и его Java-процесс)
   создаётся один раз на всё приложение и переиспользуется всеми
   экземплярами менеджера. Это предотвращает утечку процессов при
   создании новых вкладок или смене сеттингов.

3. **Отмена устаревших проверок.** Пользователь быстро набирает
   текст, каждая пауза запускает проверку. Если набирать со средней
   скоростью, задача на предыдущую версию текста может завершиться
   **после** задачи на новую. Результат устаревшей проверки придёт
   с опозданием и перетрёт актуальную подсветку. Защита — счётчик
   :attr:`LanguageCheckerManager.current_generation`: каждая задача
   запоминает своё поколение, а результат эмитится только если оно
   всё ещё совпадает с текущим.

4. **Кэш результатов.** Проверять один и тот же текст дважды
   бессмысленно, а пользователь часто возвращается к предыдущему
   состоянию (undo, отмена набора). Кэш — :class:`OrderedDict`
   ограниченного размера :data:`_CACHE_MAX`, элементы удаляются по
   LRU. Записи старше :attr:`LanguageCheckerManager._cache_ttl` секунд
   считаются устаревшими и игнорируются.

Если :mod:`language_tool_python` не установлен или не загрузился,
модуль молча отключается: :attr:`LanguageCheckerManager._init_failed`
устанавливается в ``True``, и все последующие вызовы
:meth:`~LanguageCheckerManager.schedule_check` возвращаются сразу.
"""

from __future__ import annotations

import contextlib
import subprocess
import sys
import threading
import time
from collections import OrderedDict
from typing import List, Tuple

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

try:
    import language_tool_python
except Exception:
    language_tool_python = None

_CACHE_MAX = 128
"""Максимальный размер кэша проверок."""


@contextlib.contextmanager
def _hidden_subprocess():
    """Временно скрывает окна консоли для запускаемых subprocess.

    На Windows ``language_tool_python`` запускает Java-сервер через
    ``subprocess.Popen``, что приводит к появлению мигающих окон ``cmd``.
    Данный контекстный менеджер локально подменяет ``Popen``, добавляя
    флаги ``CREATE_NO_WINDOW`` и ``STARTF_USESHOWWINDOW``.

    Подмена действует только внутри блока ``with`` и не влияет на
    остальную часть приложения.
    """
    if sys.platform != "win32":
        yield
        return

    original_popen = subprocess.Popen

    def _hidden_popen(*args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        kwargs["startupinfo"] = startupinfo
        return original_popen(*args, **kwargs)

    subprocess.Popen = _hidden_popen
    try:
        yield
    finally:
        subprocess.Popen = original_popen


class _LanguageCheckSignals(QObject):
    """Сигналы для одной задачи проверки."""

    ready = Signal(int, list)  # (generation, matches)


class _LanguageCheckTask(QRunnable):
    """Одна задача проверки текста в фоновом потоке."""

    def __init__(self, manager: "LanguageCheckerManager", text: str, generation: int):
        super().__init__()
        self._manager = manager
        self._text = text
        self._generation = generation
        self.signals = _LanguageCheckSignals()
        self.setAutoDelete(True)

    def run(self) -> None:
        matches = self._manager._check_sync(self._text)
        if self._generation == self._manager.current_generation:
            self.signals.ready.emit(self._generation, matches)


class LanguageCheckerManager(QObject):
    """Управляет проверкой грамматики через LanguageTool.

    Движок стартует лениво при первой проверке в фоне. Задачи идут
    через общий :class:`QThreadPool` с автоудалением — параллельно
    может быть запущено несколько проверок, и актуальной считается
    только последняя.
    """

    errors_ready = Signal(list)

    # --- Общий (Singleton) экземпляр движка для всех менеджеров ---
    _shared_tool = None
    _shared_tool_lock = threading.Lock()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._init_failed = language_tool_python is None
        self._cache: "OrderedDict[str, Tuple[List, float]]" = OrderedDict()
        self._cache_ttl = 10.0
        self._current_text = ""
        self.current_generation = 0
        self._pool = QThreadPool.globalInstance()

    @classmethod
    def shutdown_shared_tool(cls) -> None:
        """Закрывает глобальный экземпляр LanguageTool.

        Вызывается при выходе из приложения, чтобы гарантированно
        завершить Java-процесс и освободить память.
        """
        with cls._shared_tool_lock:
            if cls._shared_tool is not None:
                try:
                    cls._shared_tool.close()
                except Exception:
                    pass
                cls._shared_tool = None

    def _ensure_tool(self) -> bool:
        """Гарантирует, что движок инициализирован.

        Первый вызов поднимает Java-процесс LanguageTool — это может
        занять несколько секунд. Все последующие вызовы мгновенные.
        Потокобезопасно: двойная проверка под :class:`threading.Lock`
        позволяет двум задачам не создавать движок одновременно.
        Использует общий на всё приложение инстанс.
        """
        if self._init_failed:
            return False
        if LanguageCheckerManager._shared_tool is not None:
            return True

        with LanguageCheckerManager._shared_tool_lock:
            if LanguageCheckerManager._shared_tool is not None:
                return True
            try:
                # Используем контекстный менеджер для скрытия консоли Java
                with _hidden_subprocess():
                    LanguageCheckerManager._shared_tool = language_tool_python.LanguageTool("ru-RU")
                print("[LanguageTool] инициализирован (единый процесс)")
                return True
            except Exception as exc:
                print(f"[LanguageTool] init failed: {exc}")
                self._init_failed = True
                return False

    def schedule_check(self, text: str) -> None:
        """Ставит проверку текста в очередь фоновых задач."""
        if self._init_failed:
            return
        self._current_text = text
        self.current_generation += 1
        gen = self.current_generation

        task = _LanguageCheckTask(self, text, gen)
        task.signals.ready.connect(self._on_task_ready)
        self._pool.start(task)

    def _on_task_ready(self, generation: int, matches: list) -> None:
        """Принимает результат задачи и фильтрует устаревшие."""
        if generation != self.current_generation:
            return
        self.errors_ready.emit(matches)

    def _check_sync(self, text: str) -> List[Tuple[int, int, str, List[str]]]:
        """Проверяет текст синхронно, с учётом кэша."""
        if not text:
            return []
        if not self._ensure_tool():
            return []

        cached = self._cache.get(text)
        if cached is not None:
            matches, timestamp = cached
            if time.time() - timestamp < self._cache_ttl:
                self._cache.move_to_end(text)
                return matches

        try:
            # Работаем через общий экземпляр
            raw_matches = LanguageCheckerManager._shared_tool.check(text)
        except Exception as exc:
            print(f"[LanguageTool] check error: {exc}")
            return []

        matches = [
            (m.offset, m.offset + m.error_length, m.message.split("\n")[0], m.replacements[:5])
            for m in raw_matches
            if m.error_length > 0
        ]

        self._cache[text] = (matches, time.time())
        self._cache.move_to_end(text)
        while len(self._cache) > _CACHE_MAX:
            self._cache.popitem(last=False)
        return matches
