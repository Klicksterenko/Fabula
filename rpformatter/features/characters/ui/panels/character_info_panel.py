"""Верхняя панель информации о выбранном персонаже.

Показывает имя персонажа с возрастом (если он вычисляется), метаданные
(пол, дату рождения, дату мира, локацию), статус и описание (notes).

Панель подписана на два сигнала стора: ``character_details_updated``
(обновить, если изменили именно этого персонажа) и ``world_state_updated``
(обновить, потому что возраст зависит от даты мира).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme import (
    CURRENT_CHARACTER_INFO_QSS,
    apply_panel_ui_fonts,
)
from rpformatter.core.stores.characters_store import CharactersStore


_MONO_EXTRA_QSS = """
QWidget#rp_current_character_info {
    background-color: #141414;
}

QFrame#char_card {
    background-color: #1b1b1b;
    border: 1px solid #2c2c2c;
    border-radius: 8px;
}

QLabel#character_name {
    color: #f2f2f2;
    font-size: 16px;
    font-weight: 600;
    background: transparent;
}

QLabel#age_badge {
    color: #dcdcdc;
    background-color: #242424;
    border: 1px solid #3a3a3a;
    border-radius: 10px;
    padding: 2px 9px;
    font-size: 12px;
    font-weight: 500;
}

QLabel#role_badge {
    color: #8c8c8c;
    background-color: transparent;
    font-size: 11px;
    padding: 0;
}

QLabel#section_title {
    color: #8f8f8f;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1.2px;
    background: transparent;
}

QLabel#meta_key {
    color: #808080;
    font-size: 12px;
    background: transparent;
}

QLabel#meta_value {
    color: #e6e6e6;
    font-size: 13px;
    background: transparent;
}

QLabel#notes_text {
    color: #d2d2d2;
    font-size: 13px;
    background: transparent;
}

QLabel#muted_placeholder {
    color: #6b6b6b;
    font-size: 12px;
    font-style: italic;
    background: transparent;
}

QLabel#empty_hint {
    color: #6b6b6b;
    font-size: 12px;
    background: transparent;
    padding: 24px 8px;
}

QScrollArea#details_scroll {
    background: transparent;
    border: none;
}

QScrollArea#details_scroll > QWidget > QWidget {
    background: transparent;
}
"""


def _format_age(age: int) -> str:
    """Строка возраста с правильным русским склонением."""
    n = abs(age) % 100
    n1 = n % 10
    if 11 <= n <= 19:
        suffix = "лет"
    elif n1 == 1:
        suffix = "год"
    elif 2 <= n1 <= 4:
        suffix = "года"
    else:
        suffix = "лет"
    return f"{age} {suffix}"


def _format_date(raw: str) -> str:
    """``YYYY-MM-DD`` -> ``DD.MM.YYYY``; иначе возвращает как есть."""
    raw = (raw or "").strip()
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        y, m, d = raw[0:4], raw[5:7], raw[8:10]
        if y.isdigit() and m.isdigit() and d.isdigit():
            return f"{d}.{m}.{y}"
    return raw


class CurrentCharacterInfoPanel(QWidget):
    """Верхняя панель с информацией о текущем выбранном персонаже."""

    details_updated = Signal()
    """Сигнал наружу, когда панель перерисовалась."""

    def __init__(self, characters_store: CharactersStore, parent: QWidget | None = None):
        super().__init__(parent)
        self._store = characters_store
        self._current_prompt_key = ""
        self._current_character = ""

        self.setObjectName("rp_current_character_info")
        self.setStyleSheet(CURRENT_CHARACTER_INFO_QSS + _MONO_EXTRA_QSS)
        self.setMinimumWidth(210)
        self._setup_ui()

        self._store.character_details_updated.connect(self._on_character_details_updated)
        self._store.world_state_updated.connect(self._on_world_state_updated)

    # ========================================================
    # UI
    # ========================================================

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # --- Шапка: имя + возраст ---
        header_row = QHBoxLayout()
        header_row.setSpacing(8)

        self.name_label = QLabel("Персонаж не выбран")
        self.name_label.setObjectName("character_name")
        self.name_label.setWordWrap(True)
        self.name_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        header_row.addWidget(self.name_label, 1)

        self.age_badge = QLabel("")
        self.age_badge.setObjectName("age_badge")
        self.age_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.age_badge.hide()
        header_row.addWidget(self.age_badge, 0, Qt.AlignmentFlag.AlignTop)

        root.addLayout(header_row)

        self.role_badge = QLabel("")
        self.role_badge.setObjectName("role_badge")
        self.role_badge.hide()
        root.addWidget(self.role_badge)

        # --- Скролл с карточками ---
        scroll = QScrollArea()
        scroll.setObjectName("details_scroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setObjectName("details_content")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)

        # Подсказка для пустого состояния
        self.empty_hint = QLabel("Выберите персонажа из списка ниже")
        self.empty_hint.setObjectName("empty_hint")
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_hint.setWordWrap(True)
        content_layout.addWidget(self.empty_hint)

        # Карточка метаданных
        self.meta_card = QFrame()
        self.meta_card.setObjectName("char_card")
        meta_layout = QVBoxLayout(self.meta_card)
        meta_layout.setContentsMargins(12, 12, 12, 12)
        meta_layout.setSpacing(8)

        meta_title = QLabel("СВЕДЕНИЯ")
        meta_title.setObjectName("section_title")
        meta_layout.addWidget(meta_title)

        fields_layout = QVBoxLayout()
        fields_layout.setContentsMargins(0, 0, 0, 0)
        fields_layout.setSpacing(6)

        self.gender_value = self._add_meta_row(fields_layout, "Пол")
        self.birth_value = self._add_meta_row(fields_layout, "Рождение")
        self.world_value = self._add_meta_row(fields_layout, "Дата мира")
        self.location_value = self._add_meta_row(fields_layout, "Локация")

        meta_layout.addLayout(fields_layout)
        content_layout.addWidget(self.meta_card)

        # Карточка описания
        self.notes_card = QFrame()
        self.notes_card.setObjectName("char_card")
        notes_layout = QVBoxLayout(self.notes_card)
        notes_layout.setContentsMargins(12, 12, 12, 12)
        notes_layout.setSpacing(6)

        notes_title = QLabel("ОПИСАНИЕ")
        notes_title.setObjectName("section_title")
        notes_layout.addWidget(notes_title)

        self.notes_label = QLabel("")
        self.notes_label.setObjectName("notes_text")
        self.notes_label.setWordWrap(True)
        self.notes_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.notes_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )

        self.notes_empty_label = QLabel("Описание не заполнено")
        self.notes_empty_label.setObjectName("muted_placeholder")
        self.notes_empty_label.setWordWrap(True)

        notes_layout.addWidget(self.notes_label)
        notes_layout.addWidget(self.notes_empty_label)
        content_layout.addWidget(self.notes_card)
        content_layout.addStretch(1)

        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        apply_panel_ui_fonts(self)
        self._show_empty_state()

    @staticmethod
    def _add_meta_row(parent_layout: QVBoxLayout, key_text: str) -> QLabel:
        """Добавляет строку «ключ — значение» и возвращает QLabel значения."""
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        key = QLabel(key_text)
        key.setObjectName("meta_key")
        key.setFixedWidth(66)
        key.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        value = QLabel("—")
        value.setObjectName("meta_value")
        value.setWordWrap(True)
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        value.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )

        row.addWidget(key, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(value, 1)
        parent_layout.addLayout(row)
        return value

    # ========================================================
    # Публичное API / реакции на стор
    # ========================================================

    def set_character(self, prompt_key: str, character_name: str) -> None:
        self._current_prompt_key = prompt_key
        self._current_character = character_name
        self._refresh()

    def _on_character_details_updated(self, prompt_key: str, character_name: str) -> None:
        if (
            prompt_key == self._current_prompt_key
            and character_name == self._current_character
        ):
            self._refresh()
            self.details_updated.emit()

    def _on_world_state_updated(self, prompt_key: str = "") -> None:
        if prompt_key and prompt_key != self._current_prompt_key:
            return
        if self._current_character:
            self._refresh()
            self.details_updated.emit()

    # ========================================================
    # Refresh
    # ========================================================

    def _show_empty_state(self) -> None:
        self.name_label.setText("Персонаж не выбран")
        self.age_badge.hide()
        self.role_badge.hide()
        self.meta_card.hide()
        self.notes_card.hide()
        self.empty_hint.show()

    def _refresh(self) -> None:
        if not self._current_character:
            self._show_empty_state()
            return

        details = self._store.get_character_details(
            self._current_prompt_key, self._current_character
        )
        age = self._store.display_age(
            self._current_prompt_key, self._current_character
        )
        world_state = self._store.get_world_state(self._current_prompt_key)

        # Шапка
        self.name_label.setText(f"👤 {self._current_character}")
        if age is not None:
            self.age_badge.setText(_format_age(age))
            self.age_badge.show()
        else:
            self.age_badge.hide()

        # Статус
        if details.get("is_player_character", True):
            self.role_badge.setText("Управляемый персонаж")
        else:
            self.role_badge.setText("Персонаж мира (NPC)")
        self.role_badge.show()

        # Метаданные
        self.empty_hint.hide()
        self.meta_card.show()

        gender_text = CharactersStore.gender_label(details) or "Не указан"
        self.gender_value.setText(gender_text)

        birth_raw = str(details.get("birth_date", "") or "").strip()
        self.birth_value.setText(_format_date(birth_raw) or "—")

        iso_world = str(world_state.get("iso_date", "") or "").strip()
        self.world_value.setText(_format_date(iso_world) or "—")

        location = str(world_state.get("location", "") or "").strip()
        self.location_value.setText(location or "—")

        # Описание
        self.notes_card.show()
        notes = str(details.get("notes", "") or "").strip()
        if notes:
            self.notes_label.setText(notes)
            self.notes_label.show()
            self.notes_empty_label.hide()
        else:
            self.notes_label.hide()
            self.notes_empty_label.show()
