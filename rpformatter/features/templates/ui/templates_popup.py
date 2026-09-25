from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QPushButton, QTabWidget, QVBoxLayout, QWidget

from rpformatter.app.theme import TEMPLATES_POPUP_QSS
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.templates_store import TemplatesStore
from .manage_tab import ManageTemplatesTab
from .select_tab import SelectTemplateTab


class TemplatesPopup(QDialog):
    """Попап выбора и управления шаблонами."""

    def __init__(
            self,
            characters_store: CharactersStore,
            templates_store: TemplatesStore,
            parent: QWidget | None = None,
    ) -> None:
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
        self._select_tab.set_editor(editor)

    def set_prompt_key(self, prompt_key: str) -> None:
        self._select_tab.set_prompt_key(prompt_key)
