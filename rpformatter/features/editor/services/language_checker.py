from __future__ import annotations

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


class _LanguageCheckSignals(QObject):
    ready = Signal(int, list)  # (generation, matches)


class _LanguageCheckTask(QRunnable):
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

    Движок стартует лениво при первой проверке в фоне.
    """

    errors_ready = Signal(list)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._tool = None
        self._tool_lock = threading.Lock()
        self._init_failed = language_tool_python is None

        self._cache: "OrderedDict[str, Tuple[List, float]]" = OrderedDict()
        self._cache_ttl = 10.0
        self._current_text = ""
        self.current_generation = 0

        self._pool = QThreadPool.globalInstance()

    # -------------------- инициализация движка

    def _ensure_tool(self) -> bool:
        if self._init_failed:
            return False
        if self._tool is not None:
            return True
        with self._tool_lock:
            if self._tool is not None:
                return True
            try:
                self._tool = language_tool_python.LanguageTool("ru-RU")
                print("[LanguageTool] инициализирован")
                return True
            except Exception as exc:
                print(f"[LanguageTool] init failed: {exc}")
                self._init_failed = True
                return False

    # -------------------- публичное

    def schedule_check(self, text: str) -> None:
        if self._init_failed:
            return
        self._current_text = text
        self.current_generation += 1
        gen = self.current_generation

        task = _LanguageCheckTask(self, text, gen)
        task.signals.ready.connect(self._on_task_ready)
        self._pool.start(task)

    def shutdown(self) -> None:
        if self._tool is not None:
            try:
                self._tool.close()
            except Exception:
                pass
            self._tool = None

    # -------------------- внутреннее

    def _on_task_ready(self, generation: int, matches: list) -> None:
        if generation != self.current_generation:
            return
        self.errors_ready.emit(matches)

    def _check_sync(self, text: str) -> List[Tuple[int, int, str, List[str]]]:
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
            raw_matches = self._tool.check(text)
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