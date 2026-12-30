"""Верхняя панель информации о выбранном персонаже.

Высота панели равна высоте содержимого: пустого места под блоком нет,
а если описание не помещается, появляется прокрутка. Стили лежат
в ``current_character_info.qss``.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QLabel, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from rpformatter.app.theme import CURRENT_CHARACTER_INFO_QSS
from rpformatter.core.stores.characters_store import CharactersStore


def _format_age(age: int) -> str:
    """Строка возраста с правильным русским склонением."""
    n = abs(age) % 100
    if 11 <= n <= 19:
        return f"{age} лет"
    suffix = {1: "год", 2: "года", 3: "года", 4: "года"}.get(n % 10, "лет")
    return f"{age} {suffix}"


def _format_date(raw: str) -> str:
    """``YYYY-MM-DD`` -> ``DD.MM.YYYY``; иначе возвращает как есть."""
    parts = raw.strip().split("-")
    return ".".join(reversed(parts)) if len(parts) == 3 else raw.strip()


def _label(name: str, text: str = "", *, wrap: bool = False) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(wrap)
    return label


class _FitScrollArea(QScrollArea):
    """Прокручиваемая область, высота которой следует за содержимым."""

    def sizeHint(self) -> QSize:
        content = self.widget()
        if content is None:
            return super().sizeHint()
        width = self.viewport().width()
        height = content.heightForWidth(width)
        if height < 0:
            height = content.sizeHint().height()
        return QSize(content.sizeHint().width(), height)

    def minimumSizeHint(self) -> QSize:
        return QSize(0, 120)

    def eventFilter(self, watched, event) -> bool:
        if watched is self.widget() and event.type() in (
                QEvent.Type.LayoutRequest, QEvent.Type.Resize,
        ):
            self.updateGeometry()
        return super().eventFilter(watched, event)


class CurrentCharacterInfoPanel(QWidget):
    """Сведения о текущем персонаже."""

    details_updated = Signal()
    """Сигнал наружу, когда панель перерисовалась."""

    def __init__(self, characters_store: CharactersStore, parent: QWidget | None = None):
        super().__init__(parent)
        self._store = characters_store
        self._current_prompt_key = ""
        self._current_character = ""

        self.setObjectName("rp_current_character_info")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(CURRENT_CHARACTER_INFO_QSS)
        self.setMinimumWidth(210)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._setup_ui()

        self._store.character_details_updated.connect(self._on_character_details_updated)
        self._store.world_state_updated.connect(self._on_world_state_updated)

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        # 17 px — отступ текста в списке персонажей: общая левая линия.
        root.setContentsMargins(17, 8, 17, 4)

        scroll = _FitScrollArea()
        scroll.setObjectName("details_scroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        content = QWidget()
        content.setObjectName("details_content")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.empty_hint = _label("empty_hint", "Выберите персонажа из списка ниже", wrap=True)
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_hint)
        layout.addWidget(self._build_header())
        layout.addWidget(self._divider())
        layout.addWidget(self._build_facts())
        layout.addWidget(self._build_notes())
        layout.addWidget(self._divider())

        scroll.setWidget(content)
        root.addWidget(scroll)
        self._show_empty_state()

    @staticmethod
    def _divider() -> QFrame:
        line = QFrame()
        line.setObjectName("divider")
        line.setFixedHeight(1)
        return line

    def _build_header(self) -> QWidget:
        self.header = QWidget()
        box = QVBoxLayout(self.header)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(2)
        self.name_label = _label("character_name", wrap=True)
        self.name_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.subtitle = _label("subtitle", wrap=True)
        box.addWidget(self.name_label)
        box.addWidget(self.subtitle)
        return self.header

    def _build_facts(self) -> QWidget:
        self.facts = QWidget()
        grid = QGridLayout(self.facts)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)

        def add_row(row: int, title: str) -> QLabel:
            grid.addWidget(_label("meta_key", title), row, 0, Qt.AlignmentFlag.AlignTop)
            value = _label("meta_value", "—", wrap=True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(value, row, 1, Qt.AlignmentFlag.AlignTop)
            return value

        self.gender_value = add_row(0, "Пол")
        self.birth_value = add_row(1, "Рождение")
        self.world_value = add_row(2, "Дата мира")
        self.location_value = add_row(3, "Локация")
        return self.facts

    def _build_notes(self) -> QLabel:
        self.notes_label = _label("notes_text", wrap=True)
        self.notes_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return self.notes_label

    def set_character(self, prompt_key: str, character_name: str) -> None:
        self._current_prompt_key = prompt_key
        self._current_character = character_name
        self._refresh()

    def _on_character_details_updated(self, prompt_key: str, character_name: str) -> None:
        if (prompt_key, character_name) == (self._current_prompt_key, self._current_character):
            self._refresh()
            self.details_updated.emit()

    def _on_world_state_updated(self, prompt_key: str = "") -> None:
        if prompt_key and prompt_key != self._current_prompt_key:
            return
        if self._current_character:
            self._refresh()
            self.details_updated.emit()

    def _show_empty_state(self) -> None:
        for block in (self.header, self.facts, self.notes_label):
            block.hide()
        for line in self.findChildren(QFrame, "divider"):
            line.hide()
        self.empty_hint.show()

    def _refresh(self) -> None:
        name = self._current_character
        if not name:
            self._show_empty_state()
            return

        key = self._current_prompt_key
        details = self._store.get_character_details(key, name)
        world = self._store.get_world_state(key)
        age = self._store.display_age(key, name)

        self.name_label.setText(name)

        role = "Управляемый" if details.get("is_player_character", True) else "NPC"
        self.subtitle.setText(f"{_format_age(age)} · {role}" if age is not None else role)

        self.gender_value.setText(CharactersStore.gender_label(details) or "Не указан")
        self.birth_value.setText(_format_date(details.get("birth_date", "")) or "—")
        self.world_value.setText(_format_date(world["iso_date"]) or "—")
        self.location_value.setText(world["location"] or "—")

        notes = details.get("notes", "")
        self.notes_label.setText(notes)

        self.empty_hint.hide()
        self.header.show()
        self.facts.show()
        self.notes_label.setVisible(bool(notes))
        for line in self.findChildren(QFrame, "divider"):
            line.show()
