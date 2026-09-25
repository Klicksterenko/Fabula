"""Единый реестр и диспетчер горячих клавиш приложения."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QTextEdit, QWidget


@dataclass(frozen=True, slots=True)
class ShortcutSpec:
    """Описание одного действия и его комбинаций."""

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
}


def shortcut_label(action_id: str) -> str:
    """Основная комбинация для отображения в UI."""
    spec = SHORTCUT_REGISTRY.get(action_id)
    return spec.sequences[0] if spec else ""


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------

def _normalize_sequence(seq: str) -> str:
    return QKeySequence(seq).toString(QKeySequence.SequenceFormat.PortableText)


def _matches(event: QKeyEvent, seq: str) -> bool:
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
    """Перехват комбинаций в QTextEdit, которые QShortcut не получает."""

    def __init__(
            self,
            text_edit: QTextEdit,
            handlers: dict[str, Callable[[], None]],
            parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._text_edit = text_edit
        self._handlers = handlers
        self._sequences: dict[str, tuple[str, ...]] = {
            action_id: SHORTCUT_REGISTRY[action_id].sequences
            for action_id in handlers
        }
        text_edit.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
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
    """

    _DEFAULT_CONTEXT: dict[str, Qt.ShortcutContext] = {
        "editor": Qt.ShortcutContext.WidgetWithChildrenShortcut,
        "translator": Qt.ShortcutContext.WidgetWithChildrenShortcut,
        "characters": Qt.ShortcutContext.ApplicationShortcut,
        "window": Qt.ShortcutContext.WindowShortcut,
        "deepseek": Qt.ShortcutContext.WidgetWithChildrenShortcut,
    }

    def __init__(self) -> None:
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
        """Привязывает набор действий одной группы к виджету-владельцу."""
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
        """Подключает перехват хоткеев внутри QTextEdit."""
        self._bridges.append(_TextEditShortcutBridge(text_edit, handlers, owner))

    def set_group_enabled(self, group: str, enabled: bool) -> None:
        for shortcut in self._groups.get(group, []):
            shortcut.setEnabled(enabled)

    def validate_registry(self) -> None:
        """Проверяет дубликаты комбинаций внутри групп.

        Вызывается автоматически из ``__init__``; отдельный публичный
        вызов нужен только для тестов и горячего пересбора реестра.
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
        try:
            return cls._DEFAULT_CONTEXT[group]
        except KeyError:
            known = ", ".join(sorted(cls._DEFAULT_CONTEXT))
            raise ValueError(
                f"Неизвестная группа хоткеев: {group!r}. "
                f"Зарегистрированные группы: {known}"
            ) from None
