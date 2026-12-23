"""Единый реестр и диспетчер горячих клавиш приложения.

Модуль решает три задачи:

1. **Реестр.** :data:`SHORTCUT_REGISTRY` — единственный источник
   правды по хоткеям. Все комбинации в одном месте, привязаны к
   группам (редактор, переводчик, персонажи, окно).
2. **Диспетчер.** :class:`ShortcutCenter` регистрирует
   :class:`~PySide6.QtGui.QShortcut` на виджетах-владельцах,
   проверяет конфликты и умеет временно отключать целые группы —
   например, чтобы :kbd:`Ctrl+Enter` в переводчике не срабатывал
   ещё и в редакторе.
3. **Мост для QTextEdit.** :class:`_TextEditShortcutBridge`
   перехватывает комбинации, которые :class:`~PySide6.QtGui.QShortcut`
   не получает из-за того, что виджет сам их обрабатывает. Типичный
   пример — :kbd:`Ctrl+F` в :class:`~PySide6.QtWidgets.QTextEdit`.

Хоткеи разбиты на группы по зонам ответственности. Каждая группа
имеет свой контекст (например, ``widget-with-children`` для редактора
или ``application`` для панели персонажей) — это определяет, где
именно сработает комбинация.

Единственный публичный API для вызывающего кода —
:class:`ShortcutCenter` и функция :func:`shortcut_label`. Реестр
читается напрямую только для отображения в UI.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QTextEdit, QWidget


@dataclass(frozen=True, slots=True)
class ShortcutSpec:
    """Описание одного действия и его комбинаций.

    Комбинаций может быть несколько — например, ``Ctrl+Return`` и
    ``Ctrl+Enter`` обозначают одну и ту же клавишу :kbd:`Enter` на
    основной клавиатуре и на цифровом блоке. Пользователю показывается
    первая из :attr:`sequences` (см. :func:`shortcut_label`), но
    срабатывают все.

    Attributes:
        group: Название группы (``"editor"``, ``"translator"`` и т.д.).
            Определяет контекст регистрации хоткея.
        sequences: Кортеж комбинаций в формате Qt
            (``"Ctrl+Shift+A"``, ``"Esc"``). Каждая может содержать
            как альтернативные обозначения одной клавиши, так и
            реально разные комбинации.
        description: Человекочитаемое описание действия для UI
            справочника.
    """

    group: str
    sequences: tuple[str, ...]
    description: str = ""


# Реестр всех хоткеев (единственный источник правды).
SHORTCUT_REGISTRY: dict[str, ShortcutSpec] = {
    # --- редактор ---
    "new_tab": ShortcutSpec("editor", ("Ctrl+T",), "Новая вкладка"),
    "close_tab": ShortcutSpec("editor", ("Ctrl+W",), "Закрыть вкладку"),
    "next_tab": ShortcutSpec("editor", ("Ctrl+Tab",), "Следующая вкладка"),
    "prev_tab": ShortcutSpec("editor", ("Ctrl+Shift+Tab",), "Предыдущая вкладка"),
    "action": ShortcutSpec("editor", ("Ctrl+Shift+A",), "Шаблон действия"),
    "quote": ShortcutSpec("editor", ("Ctrl+Shift+Q",), "Цитата"),
    "speech": ShortcutSpec("editor", ("Ctrl+Shift+S",), "Реплика"),
    "adv_speech": ShortcutSpec("editor", ("Ctrl+Shift+D",), "Расширенная реплика"),
    "ooc": ShortcutSpec("editor", ("Ctrl+O",), "OOC-заметка"),
    "history": ShortcutSpec("editor", ("Ctrl+H",), "История сборок"),
    "build": ShortcutSpec("editor", ("Ctrl+Return", "Ctrl+Enter"), "Собрать и скопировать"),
    "build_send": ShortcutSpec("editor", ("Ctrl+Shift+Return", "Ctrl+Shift+Enter"), "Собрать и отправить"),
    "notes_search": ShortcutSpec("editor", ("Ctrl+Alt+S",), "Поиск заметок"),
    "find": ShortcutSpec("editor", ("Ctrl+F",), "Найти в тексте"),
    "template": ShortcutSpec("editor", ("Ctrl+Shift+T",), "Шаблоны"),
    "translate": ShortcutSpec("editor", ("Ctrl+Shift+G",), "Открыть переводчик"),
    # --- переводчик ---
    "translate_only": ShortcutSpec(
        "translator",
        ("Ctrl+Return", "Ctrl+Enter"),
        "Перевести",
    ),
    "translate_insert": ShortcutSpec(
        "translator",
        ("Ctrl+Shift+Return", "Ctrl+Shift+Enter"),
        "Перевести и вставить",
    ),
    "translate_replace": ShortcutSpec(
        "translator",
        ("Ctrl+Alt+Return", "Ctrl+Alt+Enter"),
        "Перевести и заменить",
    ),
    "translate_swap_langs": ShortcutSpec(
        "translator",
        ("Ctrl+Shift+L",),
        "Поменять языки местами",
    ),
    "translate_close": ShortcutSpec("translator", ("Esc",), "Закрыть переводчик"),
    # --- панель персонажей ---
    **{
        f"character_{n}": ShortcutSpec("characters", (f"Ctrl+{n}",), f"Выбрать персонажа {n}")
        for n in range(1, 10)
    },
    # --- главное окно ---
    "regenerate": ShortcutSpec("window", ("Ctrl+R",), "Перегенерировать ответ DeepSeek"),
    "open_devtools": ShortcutSpec("window", ("Ctrl+Shift+I",), "Открыть Web Inspector"),
    "chat_history": ShortcutSpec("window", ("Ctrl+Shift+H",), "История сообщений чата DeepSeek"),

}
"""Единый реестр всех горячих клавиш приложения.

Ключ — идентификатор действия. Он используется в трёх местах:
в этом реестре, в словарях колбэков при регистрации через
:meth:`ShortcutCenter.bind_group` и в
:func:`~rpformatter.shared.shortcuts.shortcut_label` при отображении
подсказок.

.. warning::
   Реестр не должен содержать дубликатов комбинаций внутри одной
   группы — это проверяется в :meth:`ShortcutCenter.validate_registry`
   при создании центра и падает с :class:`ValueError`. Дубликаты
   между *разными* группами допустимы: например,
   ``build`` в группе ``editor`` и ``translate_only`` в группе
   ``translator`` используют одну и ту же комбинацию, и это
   сознательное решение — группы не активны одновременно.
"""


def shortcut_label(action_id: str) -> str:
    """Возвращает основную комбинацию для отображения в UI.

    Из :attr:`ShortcutSpec.sequences` берётся первая — она считается
    «канонической» для показа пользователю. Используется в тултипах
    кнопок и в справке по горячим клавишам.

    Args:
        action_id: Идентификатор действия из
            :data:`SHORTCUT_REGISTRY`.

    Returns:
        Строка комбинации (например, ``"Ctrl+Shift+A"``) или пустая
        строка, если действия нет в реестре.
    """
    spec = SHORTCUT_REGISTRY.get(action_id)
    return spec.sequences[0] if spec else ""


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------

def _normalize_sequence(seq: str) -> str:
    """Приводит комбинацию к каноническому виду для сравнения.

    Разные записи одной клавиши (``Ctrl+Return`` и ``Ctrl+Enter``)
    Qt нормализует в единое представление. Это нужно для проверки
    конфликтов в :meth:`ShortcutCenter.validate_registry` и
    :meth:`ShortcutCenter.bind_group`.

    Args:
        seq: Комбинация в формате Qt.

    Returns:
        Нормализованная portable-строка.
    """
    return QKeySequence(seq).toString(QKeySequence.SequenceFormat.PortableText)


def _matches(event: QKeyEvent, seq: str) -> bool:
    """Проверяет, соответствует ли событие клавиши комбинации.

    Требует **точного** совпадения (``ExactMatch``), а не частичного.
    Это значит, что лишние модификаторы не игнорируются: если
    зарегистрировано ``Ctrl+F``, то ``Ctrl+Shift+F`` не сработает.

    Ошибки от Qt (``AttributeError``, ``RuntimeError``,
    ``TypeError``) перехватываются и трактуются как «не совпало».
    Это защита от невалидных комбинаций и от странных событий
    клавиатуры, которые Qt может прислать в нестандартных
    конфигурациях.

    Args:
        event: Событие нажатия клавиши.
        seq: Комбинация для сравнения.

    Returns:
        ``True``, если событие точно соответствует комбинации.
    """
    try:
        return (
                QKeySequence(event.keyCombination()).matches(QKeySequence(seq))
                == QKeySequence.SequenceMatch.ExactMatch
        )
    except (AttributeError, RuntimeError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Мост для QTextEdit
# ---------------------------------------------------------------------------

class _TextEditShortcutBridge(QObject):
    """Перехват комбинаций в :class:`QTextEdit`, которые QShortcut не получает.

    :class:`~PySide6.QtWidgets.QTextEdit` обрабатывает часть клавиатурных
    комбинаций сам (например, :kbd:`Ctrl+F` открывает встроенный поиск
    Qt), и они не доходят до :class:`~PySide6.QtGui.QShortcut`.
    Мост устанавливает фильтр событий на виджет и перехватывает
    комбинации до того, как их получит сам QTextEdit.

    Мост подключается методом
    :meth:`ShortcutCenter.register_text_edit_bridge`. Каждый экземпляр
    живёт столько же, сколько владелец (обычно — редактор).
    """

    def __init__(
            self,
            text_edit: QTextEdit,
            handlers: dict[str, Callable[[], None]],
            parent: QObject | None = None,
    ) -> None:
        """Устанавливает фильтр событий на указанный виджет.

        Комбинации берутся из реестра по идентификаторам действий,
        переданным в ``handlers``. Кэшируются в :attr:`_sequences`,
        чтобы не искать их в реестре на каждое событие.

        Args:
            text_edit: Виджет редактора, на котором перехватываются
                комбинации.
            handlers: Карта «идентификатор действия → обработчик».
                Все идентификаторы должны быть в
                :data:`SHORTCUT_REGISTRY`.
            parent: Qt-родитель моста. Обычно — владелец виджета.
        """
        super().__init__(parent)
        self._text_edit = text_edit
        self._handlers = handlers
        self._sequences: dict[str, tuple[str, ...]] = {
            action_id: SHORTCUT_REGISTRY[action_id].sequences
            for action_id in handlers
        }
        text_edit.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Перехватывает нажатия клавиш и вызывает подходящий обработчик.

        Проверяет три условия: событие пришло от нашего виджета, это
        нажатие клавиши, и комбинация совпала с одной из
        зарегистрированных. При совпадении вызывает обработчик и
        возвращает ``True`` — событие не дойдёт до QTextEdit и его
        встроенные комбинации не сработают.

        Args:
            watched: Виджет, поймавший событие.
            event: Событие Qt.

        Returns:
            ``True``, если событие перехвачено; иначе ``False``,
            чтобы Qt продолжил обычную обработку.
        """
        if (
                watched is not self._text_edit
                or event.type() != QEvent.Type.KeyPress
                or not isinstance(event, QKeyEvent)
        ):
            return False

        for action_id, sequences in self._sequences.items():
            if any(_matches(event, seq) for seq in sequences):
                self._handlers[action_id]()
                return True
        return False


# ---------------------------------------------------------------------------
# Диспетчер
# ---------------------------------------------------------------------------

class ShortcutCenter:
    """Регистрирует хоткеи по группам, проверяет конфликты,
    позволяет временно отключать целые группы (например, editor при
    открытом переводчике).

    Один экземпляр на приложение создаётся в
    :class:`~rpformatter.app.window.RPFormatterWindow` и передаётся
    всем фичам. Так один центр знает обо всех зарегистрированных
    хоткеях и может отключать группы целиком.

    Конфликты комбинаций внутри группы проверяются дважды: при
    создании (:meth:`validate_registry`) и при регистрации
    конкретного действия (:meth:`bind_group`). Обе проверки
    падают с :class:`ValueError`, потому что конфликт — это ошибка
    программиста, а не пользователя.
    """

    _DEFAULT_CONTEXT: dict[str, Qt.ShortcutContext] = {
        "editor": Qt.ShortcutContext.WidgetWithChildrenShortcut,
        "translator": Qt.ShortcutContext.WidgetWithChildrenShortcut,
        "characters": Qt.ShortcutContext.ApplicationShortcut,
        "window": Qt.ShortcutContext.WindowShortcut,
        "deepseek": Qt.ShortcutContext.WidgetWithChildrenShortcut,
    }
    """Контекст по умолчанию для каждой группы.

    Контекст определяет, где сработает комбинация:

    - ``WidgetWithChildrenShortcut`` — только в виджете-владельце
      и его потомках. Подходит для групп, привязанных к конкретной
      панели.
    - ``ApplicationShortcut`` — в любом месте приложения, где активен
      виджет. Используется для быстрого выбора персонажа.
    - ``WindowShortcut`` — в пределах активного окна. Используется
      для действий главного окна.

    Группа, которой нет в этой карте, вызовет :class:`ValueError`
    при регистрации через :meth:`bind_group` — с подсказкой, какие
    группы зарегистрированы.
    """

    def __init__(self) -> None:
        """Создаёт центр и проверяет реестр на дубликаты.

        Проверка через :meth:`validate_registry` падает с
        :class:`ValueError`, если в :data:`SHORTCUT_REGISTRY` есть
        две одинаковые комбинации внутри одной группы. Так ошибка
        ловится сразу при старте, а не при первом нажатии.
        """
        self._shortcuts: list[QShortcut] = []
        self._groups: dict[str, list[QShortcut]] = {}
        self._occupied: dict[tuple[str, str], str] = {}
        self._bridges: list[_TextEditShortcutBridge] = []
        self.validate_registry()

    # ------------------------------------------------------------------ API

    def bind_group(
            self,
            group: str,
            owner: QWidget,
            callbacks: dict[str, Callable[[], None]],
            *,
            context: Qt.ShortcutContext | None = None,
            text_edits: dict[str, QTextEdit] | None = None,
    ) -> None:
        """Привязывает набор действий одной группы к виджету-владельцу.

        Для каждого идентификатора из ``callbacks`` берётся запись
        из :data:`SHORTCUT_REGISTRY` и для каждой комбинации
        создаётся :class:`~PySide6.QtGui.QShortcut`. Комбинации
        нормализуются и проверяются на конфликты внутри группы.

        Если передан ``text_edits``, для указанных действий
        дополнительно ставится мост-перехватчик — он нужен для
        комбинаций, которые сам QTextEdit обрабатывает раньше.

        Args:
            group: Название группы. Должна совпадать с ``group``
                каждого действия в ``callbacks``.
            owner: Виджет-владелец хоткеев. Определяет область
                действия через контекст.
            callbacks: Карта «идентификатор действия → обработчик».
                Для каждого идентификатора должен быть
                :class:`ShortcutSpec` в реестре с той же группой.
            context: Контекст регистрации. Если не передан —
                используется значение из :attr:`_DEFAULT_CONTEXT`
                для этой группы.
            text_edits: Опциональная карта «идентификатор действия →
                виджет QTextEdit», для которого нужен мост.
                Используется для комбинаций, которые QTextEdit
                перехватывает сам.

        Raises:
            KeyError: Если идентификатор действия не найден в реестре.
            ValueError: Если группа действия не совпадает с ``group``,
                или комбинация уже занята другим действием в этой же
                группе, или группа не описана в
                :attr:`_DEFAULT_CONTEXT`.
        """
        shortcut_context = context or self._default_context(group)
        group_shortcuts = self._groups.setdefault(group, [])

        for action_id, callback in callbacks.items():
            spec = SHORTCUT_REGISTRY.get(action_id)
            if spec is None:
                raise KeyError(f"Неизвестное действие: {action_id}")
            if spec.group != group:
                raise ValueError(
                    f"Действие {action_id!r} относится к группе {spec.group!r}, "
                    f"а не к {group!r}"
                )

            for seq in spec.sequences:
                portable = _normalize_sequence(seq)
                slot = (group, portable)
                if slot in self._occupied:
                    raise ValueError(
                        f"Конфликт хоткеев: {portable!r} в группе {group!r} "
                        f"уже занят {self._occupied[slot]!r}, "
                        f"попытка назначить {action_id!r}"
                    )
                self._occupied[slot] = action_id

                shortcut = QShortcut(QKeySequence(seq), owner)
                shortcut.setContext(shortcut_context)
                shortcut.activated.connect(lambda cb=callback: cb())
                self._shortcuts.append(shortcut)
                group_shortcuts.append(shortcut)

        if text_edits:
            by_edit: dict[QTextEdit, dict[str, Callable[[], None]]] = {}
            for action_id, text_edit in text_edits.items():
                by_edit.setdefault(text_edit, {})[action_id] = callbacks[action_id]
            for text_edit, handlers in by_edit.items():
                self.register_text_edit_bridge(text_edit, handlers, owner)

    def register_text_edit_bridge(
            self,
            text_edit: QTextEdit,
            handlers: dict[str, Callable[[], None]],
            owner: QObject | None = None,
    ) -> None:
        """Подключает перехват хоткеев внутри QTextEdit.

        Нужен для комбинаций, которые сам :class:`QTextEdit`
        обрабатывает до того, как их увидит :class:`QShortcut` —
        например, :kbd:`Ctrl+F` (встроенный поиск). Мост
        устанавливает фильтр событий и вызывает обработчики раньше.

        Args:
            text_edit: Виджет редактора.
            handlers: Карта «идентификатор действия → обработчик».
            owner: Qt-родитель моста. Определяет время жизни:
                при удалении владельца мост тоже удалится.
        """
        self._bridges.append(_TextEditShortcutBridge(text_edit, handlers, owner))

    def set_group_enabled(self, group: str, enabled: bool) -> None:
        """Включает или отключает все комбинации одной группы.

        Используется, когда активен модальный интерфейс с собственным
        набором хоткеев — например, при открытом переводчике группа
        ``editor`` отключается, чтобы :kbd:`Ctrl+Enter` не срабатывал
        в фоновом редакторе.

        Мосты (см. :class:`_TextEditShortcutBridge`) не отключаются:
        они перехватывают события внутри QTextEdit, а не через
        QShortcut, и живут на уровне виджета-редактора, который в
        момент отключения группы обычно не в фокусе.

        Args:
            group: Название группы.
            enabled: ``True`` — включить, ``False`` — отключить.
        """
        for shortcut in self._groups.get(group, []):
            shortcut.setEnabled(enabled)

    def validate_registry(self) -> None:
        """Проверяет дубликаты комбинаций внутри групп.

        Вызывается автоматически из :meth:`__init__`, дополнительный
        публичный вызов нужен только для тестов и горячего пересбора
        реестра.

        Дубликаты *между разными группами* допустимы, потому что
        группы обычно не активны одновременно. Но внутри одной
        группы две одинаковые комбинации — ошибка.

        Raises:
            ValueError: Если в реестре есть дубликат: с указанием
                обеих конфликтующих записей.
        """
        seen: dict[tuple[str, str], str] = {}
        for action_id, spec in SHORTCUT_REGISTRY.items():
            for seq in spec.sequences:
                key = (spec.group, _normalize_sequence(seq))
                if key in seen:
                    raise ValueError(
                        f"Дубликат в реестре: {seq!r} в группе {spec.group!r} "
                        f"({seen[key]!r} и {action_id!r})"
                    )
                seen[key] = action_id

    # ------------------------------------------------------------------ внутреннее

    @classmethod
    def _default_context(cls, group: str) -> Qt.ShortcutContext:
        """Возвращает контекст по умолчанию для группы.

        Если группа не описана в :attr:`_DEFAULT_CONTEXT`, падает с
        :class:`ValueError` и подсказкой — со списком известных групп.
        Это лучше голого :class:`KeyError`: сразу видно, что
        проблема в опечатке или забытой регистрации.

        Args:
            group: Название группы.

        Returns:
            Контекст регистрации хоткеев для этой группы.

        Raises:
            ValueError: Если группа не описана.
        """
        try:
            return cls._DEFAULT_CONTEXT[group]
        except KeyError:
            known = ", ".join(sorted(cls._DEFAULT_CONTEXT))
            raise ValueError(
                f"Неизвестная группа хоткеев: {group!r}. "
                f"Зарегистрированные группы: {known}"
            ) from None
