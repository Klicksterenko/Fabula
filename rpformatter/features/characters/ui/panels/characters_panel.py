"""Панель списка управляемых персонажей и информации о текущем.

Составной виджет из двух частей:

- **Верх** — :class:`~rpformatter.features.characters.ui.panels.character_info_panel.CurrentCharacterInfoPanel`
  с именем и нарядом текущего персонажа.
- **Низ** — список управляемых персонажей с горячими клавишами
  :kbd:`Ctrl+1`…:kbd:`Ctrl+9`.

Метаданные персонажей (имя, дата, пол) редактируются только через
«Настройки → Сеттинги → Персонажи». Здесь — выбор и просмотр.
Редактор обвеса (одежда, пресеты, наряд) открывается по двойному
клику или из кнопки в панели информации.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme import (
    CHARACTERS_QSS,
    FONT_PT_BODY,
    SPLITTER_QSS,
    apply_panel_ui_fonts,
    ui_font,
)
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.features.characters.ui.panels.character_info_panel import CurrentCharacterInfoPanel
from rpformatter.shared.shortcuts.shortcuts import ShortcutCenter


class CharactersPanel(QWidget):
    """Панель списка управляемых персонажей (из лорбука) + детальной информации.

    Источник списка персонажей — лорбук сеттинга, отфильтрованный по
    флагу ``is_player_character``. Обновление из лорбука приходит через
    сигнал
    :attr:`~rpformatter.core.stores.characters_store.CharactersStore.characters_list_updated`
    после сохранения настроек.

    Внутри — вертикальный сплиттер: сверху информация о выбранном
    персонаже, снизу список всех. Пропорции 2:3.
    """

    character_selected = Signal(str)
    """Эмитится при выборе персонажа. Аргумент — полное имя."""

    characters_updated = Signal()
    """Эмитится после любого обновления списка или деталей."""

    def __init__(
            self,
            characters_store: CharactersStore,
            parent: QWidget | None = None,
            shortcut_center: ShortcutCenter | None = None,
    ):
        """Создаёт панель и настраивает горячие клавиши.

        Args:
            characters_store: Стор персонажей.
            parent: Родительский виджет.
            shortcut_center: Центр горячих клавиш. Если ``None``,
                создаётся собственный — панель будет работать, но
                без общей координации групп (например, конфликты с
                редактором не отловятся).
        """
        super().__init__(parent)
        self._store = characters_store
        self._shortcut_center = shortcut_center
        self._current_prompt_key = ""
        self._characters: list[str] = []
        self._current_character = ""

        self.setObjectName("rp_sidebar")
        self.setStyleSheet(CHARACTERS_QSS)
        self.setMinimumWidth(280)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(0)

        self._splitter = QSplitter(Qt.Orientation.Vertical)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setStyleSheet(SPLITTER_QSS)
        layout.addWidget(self._splitter, stretch=1)

        # Верх — детальная информация о выбранном персонаже
        self.details_panel = CurrentCharacterInfoPanel(self._store)
        self.details_panel.details_updated.connect(self._on_details_updated)
        self._splitter.addWidget(self.details_panel)

        # Низ — список управляемых персонажей
        list_container = QWidget()
        list_layout = QVBoxLayout(list_container)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(8)

        lbl_chars = QLabel("Список персонажей")
        lbl_chars.setObjectName("rp_sidebar_section")
        lbl_chars.setStyleSheet(CHARACTERS_QSS)
        list_layout.addWidget(lbl_chars)

        self.char_list = QListWidget()
        self.char_list.setObjectName("rp_char_list")
        self.char_list.setStyleSheet(CHARACTERS_QSS)
        self.char_list.setMinimumHeight(160)
        self.char_list.currentItemChanged.connect(self._on_current_item_changed)
        self.char_list.itemDoubleClicked.connect(self._on_item_double_clicked)

        list_layout.addWidget(self.char_list, stretch=1)
        self._splitter.addWidget(list_container)

        self._splitter.setStretchFactor(0, 2)
        self._splitter.setStretchFactor(1, 3)

        # Мгновенное обновление при изменении лорбука из настроек
        self._store.characters_list_updated.connect(self._on_characters_list_updated)

        self._bind_shortcuts()
        apply_panel_ui_fonts(self)
        self.char_list.setFont(ui_font(FONT_PT_BODY))

    # ========================================================
    # ПУБЛИЧНОЕ
    # ========================================================

    def set_prompt_key(self, prompt_key: str) -> None:
        """Переключает панель на другой сеттинг.

        Игнорируется, если ключ не изменился — чтобы не дёргать
        перерисовку зря.

        Args:
            prompt_key: Название сеттинга.
        """
        if self._current_prompt_key == prompt_key:
            return
        self._current_prompt_key = prompt_key
        self._refresh()

    def get_current_character(self) -> str:
        """Возвращает полное имя текущего выбранного персонажа или пустую строку."""
        return self._current_character

    # ========================================================
    # РЕФРЕШ
    # ========================================================

    def _refresh(self) -> None:
        """Перестраивает список персонажей и обновляет панель деталей.

        Если текущий персонаж перестал быть управляемым (например, был
        снят флаг в лорбуке) — стор сам выберет первого доступного,
        вызывая :meth:`~rpformatter.core.stores.characters_store.CharactersStore.refresh_current_if_missing`.

        Во время перестройки сигналы списка блокируются, чтобы
        программное выделение не интерпретировалось как выбор
        пользователем.
        """
        self._store.refresh_current_if_missing(self._current_prompt_key)
        snapshot = self._store.get_snapshot(self._current_prompt_key)
        self._characters = list(snapshot.characters)

        if snapshot.current_character and snapshot.current_character in self._characters:
            self._current_character = snapshot.current_character
        elif self._characters:
            self._current_character = self._characters[0]
        else:
            self._current_character = ""

        role = Qt.ItemDataRole.UserRole
        self.char_list.blockSignals(True)
        self.char_list.clear()

        for i, name in enumerate(self._characters):
            item = QListWidgetItem(f"{i + 1}. {name}")
            item.setData(role, name)
            self.char_list.addItem(item)

        if self._current_character:
            for row in range(self.char_list.count()):
                it = self.char_list.item(row)
                if it and it.data(role) == self._current_character:
                    self.char_list.setCurrentItem(it)
                    break

        self.char_list.blockSignals(False)

        self.details_panel.set_character(self._current_prompt_key, self._current_character)
        self.characters_updated.emit()

    def _on_characters_list_updated(self, prompt_key: str) -> None:
        """Реагирует на изменение списка управляемых персонажей в сторе.

        Сигнал приходит для конкретного сеттинга — если он не наш,
        ничего не делаем.

        Args:
            prompt_key: Название сеттинга из сигнала.
        """
        if prompt_key != self._current_prompt_key:
            return
        self._refresh()

    # ========================================================
    # ВЗАИМОДЕЙСТВИЕ
    # ========================================================

    def _on_current_item_changed(self, current: QListWidgetItem | None) -> None:
        """Реагирует на выбор другого персонажа в списке.

        Пропускает срабатывания, если имя совпадает с текущим — такие
        события приходят при программной установке выделения.

        Args:
            current: Новый выделенный элемент. ``None``, если выделение
                снято полностью (обычно не происходит).
        """
        if current is None:
            return
        name = current.data(Qt.ItemDataRole.UserRole) or current.text()
        if name == self._current_character:
            return
        self._current_character = name
        self._store.set_current_character(self._current_prompt_key, name)
        self.character_selected.emit(name)
        self.details_panel.set_character(self._current_prompt_key, name)

    def _on_item_double_clicked(self, _item: QListWidgetItem) -> None:
        """Открывает редактор обвеса для выбранного персонажа.

        То же, что кнопка «Редактировать персонажа» в панели информации.
        Импорт диалога ленивый — чтобы избежать циклической зависимости
        между модулями фичи.
        """
        if not self._current_character:
            return

        from rpformatter.features.characters.ui.dialogs.character_editor import CharacterEditorDialog

        dlg = CharacterEditorDialog(
            store=self._store,
            prompt_key=self._current_prompt_key,
            character_name=self._current_character,
            parent=self,
        )
        if dlg.exec() == dlg.DialogCode.Accepted:
            self._refresh()

    def _on_details_updated(self) -> None:
        """Проксирует сигнал от панели информации наружу."""
        self.characters_updated.emit()

    # ========================================================
    # ШОРТКАТЫ
    # ========================================================

    def _bind_shortcuts(self) -> None:
        """Регистрирует :kbd:`Ctrl+1`…:kbd:`Ctrl+9` для быстрого выбора.

        Каждая комбинация привязывается к ``_select_by_index(n)`` через
        лямбду с зафиксированным ``n``. Если центр горячих клавиш не
        передан, создаётся собственный — приложение будет работать, но
        без координации с редактором.
        """
        if self._shortcut_center is None:
            self._shortcut_center = ShortcutCenter()
        callbacks = {
            f"character_{n}": (lambda idx=n: self._select_by_index(idx))
            for n in range(1, 10)
        }
        self._shortcut_center.bind_group("characters", self, callbacks)

    def _select_by_index(self, one_based: int) -> None:
        """Выделяет персонажа по номеру (1-based).

        Выделение через ``setCurrentRow`` автоматически триггерит
        :meth:`_on_current_item_changed`, который обновляет стор и
        эмитит ``character_selected``.

        Args:
            one_based: Номер персонажа из :kbd:`Ctrl+N`, где N — 1–9.
        """
        idx = one_based - 1
        if 0 <= idx < self.char_list.count():
            self.char_list.setCurrentRow(idx)
