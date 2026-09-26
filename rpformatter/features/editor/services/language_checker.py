"""Управление проверкой грамматики через LanguageTool.

Модуль — сервисный слой фичи editor: использует Qt (сигналы, пул
потоков), но не виджеты. Отвечает за весь цикл проверки текста:

1. **Ленивая инициализация движка.** LanguageTool при создании
   поднимает Java-процесс и парсит словари — это занимает несколько
   секунд. Если делать это при старте приложения, окно открывается
   с задержкой. Поэтому движок инициализируется при первой проверке,
   а сама проверка идёт в фоновом потоке через :class:`QThreadPool`.

2. **Отмена устаревших проверок.** Пользователь быстро набирает
   текст, каждая пауза запускает проверку. Если набирать со средней
   скоростью, задача на предыдущую версию текста может завершиться
   **после** задачи на новую. Результат устаревшей проверки придёт
   с опозданием и перетрёт актуальную подсветку. Защита — счётчик
   :attr:`LanguageCheckerManager.current_generation`: каждая задача
   запоминает своё поколение, а результат эмитится только если оно
   всё ещё совпадает с текущим.

3. **Кэш результатов.** Проверять один и тот же текст дважды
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
"""Максимальный размер кэша проверок.

Каждая запись — это исходный текст и результат его проверки. Тексты
редактора редко бывают длиннее пары тысяч символов, так что 128 записей
покрывают несколько минут активного набора, не занимая много памяти.
"""


class _LanguageCheckSignals(QObject):
    """Сигналы для одной задачи проверки.

    Нужен отдельный QObject, потому что :class:`QRunnable` не наследует
    QObject и не может иметь собственных сигналов. Задача создаёт
    экземпляр сигналов, и через него эмитит результат.
    """

    ready = Signal(int, list)  # (generation, matches)


class _LanguageCheckTask(QRunnable):
    """Одна задача проверки текста в фоновом потоке.

    Запускается через :class:`QThreadPool`. Извлекает результат через
    :meth:`LanguageCheckerManager._check_sync` — тот же метод, что
    вызывается синхронно для кэша. Результат эмитится через сигнал
    :attr:`_LanguageCheckSignals.ready`, но только если поколение
    задачи всё ещё актуально.

    Автоудаление включено (``setAutoDelete(True)``): после завершения
    задача удаляется пулом сама, а мы не храним на неё ссылок.
    """

    def __init__(self, manager: "LanguageCheckerManager", text: str, generation: int):
        super().__init__()
        self._manager = manager
        self._text = text
        self._generation = generation
        self.signals = _LanguageCheckSignals()
        self.setAutoDelete(True)

    def run(self) -> None:
        """Выполняется в потоке пула.

        Проверяет текст и эмитит результат, если поколение совпадает
        с текущим. Если за время проверки пользователь набрал новый
        текст, поколение уже другое — результат отбрасывается, не
        доходя до UI.
        """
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
    """Эмитится с результатами актуальной проверки.

    Аргумент — список ошибок, каждая в формате
    ``(start, end, message, suggestions)``:

    - ``start``, ``end`` — позиции в тексте,
    - ``message`` — человекочитаемое описание (без переводов строк),
    - ``suggestions`` — до пяти вариантов замены.

    Устаревшие результаты не эмитятся: фильтр по ``current_generation``
    срабатывает до сигнала.
    """

    def __init__(self, parent: QObject | None = None) -> None:
        """Создаёт менеджер. Движок пока не инициализируется.

        Args:
            parent: Qt-родитель. Обычно — редактор, который владеет
                менеджером.
        """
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
        """Гарантирует, что движок инициализирован.

        Первый вызов поднимает Java-процесс LanguageTool — это может
        занять несколько секунд. Все последующие вызовы мгновенные.
        Потокобезопасно: двойная проверка под :class:`threading.Lock`
        позволяет двум задачам не создавать движок одновременно.

        Если инициализация упала (нет Java, битые словари),
        :attr:`_init_failed` устанавливается в ``True`` и больше
        попыток не делается.

        Returns:
            ``True``, если движок готов к работе. ``False``, если
            проверка невозможна.
        """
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
        """Ставит проверку текста в очередь фоновых задач.

        Поколение инкрементируется, и задача запоминает его. Когда
        результат вернётся, он эмитится только если поколение всё
        ещё актуально. Так защищаемся от «гонки»: при быстром наборе
        несколько проверок идут параллельно, и до UI доходит только
        результат последней.

        Если :mod:`language_tool_python` недоступен — метод ничего
        не делает и не создаёт задачи.

        Args:
            text: Полный текст документа. Пустой текст тоже проверяется
                (задача мгновенно возвращает пустой список), что
                корректно очищает прежние подсветки.
        """
        if self._init_failed:
            return
        self._current_text = text
        self.current_generation += 1
        gen = self.current_generation

        task = _LanguageCheckTask(self, text, gen)
        task.signals.ready.connect(self._on_task_ready)
        self._pool.start(task)

    def shutdown(self) -> None:
        """Закрывает движок, освобождая Java-процесс.

        Вызывается при уничтожении редактора. Без этого LanguageTool
        оставляет Java-процесс в памяти и он висит до перезагрузки
        системы.

        Ошибки при закрытии игнорируются — движок может быть уже
        закрыт или не инициализирован вовсе.
        """
        if self._tool is not None:
            try:
                self._tool.close()
            except Exception:
                pass
            self._tool = None

    # -------------------- внутреннее

    def _on_task_ready(self, generation: int, matches: list) -> None:
        """Принимает результат задачи и фильтрует устаревшие.

        Вызывается по сигналу от фоновой задачи. Если поколение
        устарело — результат отбрасывается. Так как сигнал приходит
        в главный поток (Qt-механизм), :attr:`current_generation`
        читается из него же — синхронизация не нужна.

        Args:
            generation: Поколение задачи.
            matches: Список найденных ошибок.
        """
        if generation != self.current_generation:
            return
        self.errors_ready.emit(matches)

    def _check_sync(self, text: str) -> List[Tuple[int, int, str, List[str]]]:
        """Проверяет текст синхронно, с учётом кэша.

        Вызывается из фонового потока — внутри задачи или напрямую,
        если кэш уже содержит результат. Ошибки сети и таймауты
        LanguageTool не поднимают исключения, а логируются и
        возвращают пустой список: пользователь не должен видеть
        сломанную подсветку из-за временных проблем движка.

        Формат ошибки сжимается: берётся только первая строка
        сообщения (LanguageTool добавляет длинные пояснения после
        перевода строки), предложения замен обрезаются до пяти.

        Args:
            text: Полный текст для проверки.

        Returns:
            Список ошибок в формате
            ``(start, end, message, suggestions)``.
        """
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
