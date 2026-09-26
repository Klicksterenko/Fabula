"""Попап выбора и управления шаблонами.

Диалог с двумя вкладками:

- **«Выбор шаблона»** — основная рабочая область: список шаблонов,
  предпросмотр, параметры, кнопка вставки.
- **«Управление»** — редактирование и сортировка списка.

Связь между вкладками односторонняя: изменения в «Управлении»
эмитят сигнал, на который подписан «Выбор шаблона». Обратной связи
нет — «Управление» не интересуется, что происходит в «Выборе».

Попап — модель ``Qt.Tool``: он не забирает фокус у главного окна
целиком, но остаётся поверх него. Сделан немодальным, чтобы
пользователь мог продолжать работать с редактором, не закрывая
шаблоны.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QPushButton, QTabWidget, QVBoxLayout, QWidget

from rpformatter.app.theme import TEMPLATES_POPUP_QSS
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.templates_store import TemplatesStore
from .manage_tab import ManageTemplatesTab
from .select_tab import SelectTemplateTab


class TemplatesPopup(QDialog):
    """Попап выбора и управления шаблонами.

    Внешний API — три метода: :meth:`set_editor`, :meth:`set_prompt_key`
    и стандартный :meth:`~PySide6.QtWidgets.QWidget.show`. Всё
    остальное — внутренняя механика вкладок.
    """

    def __init__(
            self,
            characters_store: CharactersStore,
            templates_store: TemplatesStore,
            parent: QWidget | None = None,
    ) -> None:
        """Создаёт попап и обе вкладки.

        Вкладка «Выбор шаблона» получает оба стора — ей нужны и
        шаблоны, и персонажи. Вкладке «Управление» достаточно только
        шаблонов.

        Args:
            characters_store: Стор персонажей.
            templates_store: Стор шаблонов.
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self.setWindowTitle("Шаблоны текста")
        self.setMinimumSize(650, 600)
        self.setWindowFlags(Qt.WindowType.Tool)
        self.setModal(False)
        self.setStyleSheet(TEMPLATES_POPUP_QSS)

        layout = QVBoxLayout(self)

        self._tabs = QTabWidget()
        layout.addWidget(self._tabs)

        self._select_tab = SelectTemplateTab(characters_store, templates_store)
        self._tabs.addTab(self._select_tab, "Выбор шаблона")

        self._manage_tab = ManageTemplatesTab(templates_store)
        self._manage_tab.changed.connect(self._select_tab.refresh_list)
        self._tabs.addTab(self._manage_tab, "Управление")

        close_btn = QPushButton("Закрыть")
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    # ---------------------------------------------------------- публичный API

    def set_editor(self, editor) -> None:
        """Задаёт редактор для вставки шаблонов.

        Делегирует в :meth:`SelectTemplateTab.set_editor` — сама
        вкладка хранит ссылку и использует её при нажатии кнопки
        «Вставить в текст».

        Args:
            editor: Активный виджет редактора или ``None``.
        """
        self._select_tab.set_editor(editor)

    def set_prompt_key(self, prompt_key: str) -> None:
        """Задаёт активный сеттинг для списка персонажей.

        Делегирует в :meth:`SelectTemplateTab.set_prompt_key`.
        Вызывается при смене сеттинга в главном окне — попап
        перечитывает список управляемых персонажей для выпадающих
        списков.

        Args:
            prompt_key: Название активного сеттинга.
        """
        self._select_tab.set_prompt_key(prompt_key)
