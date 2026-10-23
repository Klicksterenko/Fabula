"""Попап шаблонов: одна страница, master-detail."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme import TEMPLATES_POPUP_QSS
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.templates_store import TemplatesStore
from rpformatter.features.templates.panels.editor_panel import TemplateEditorPanel
from rpformatter.features.templates.panels.list_panel import TemplateListPanel
from rpformatter.features.templates.panels.preview_panel import TemplatePreviewPanel


class TemplatesPopup(QDialog):
    """Попап шаблонов: список слева, предпросмотр/редактор справа."""

    def __init__(
            self,
            characters_store: CharactersStore,
            templates_store: TemplatesStore,
            parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._store = templates_store
        self._editing_original_name: str | None = None

        self.setWindowTitle("Шаблоны текста")
        self.resize(1100, 700)
        self.setMinimumSize(900, 600)
        self.setWindowFlags(Qt.WindowType.Tool)
        self.setModal(False)
        self.setStyleSheet(TEMPLATES_POPUP_QSS)

        self._build_ui(characters_store, templates_store)
        self._connect()

    # ---------------------------------------------------------- UI

    def _build_ui(self, characters_store, templates_store) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setChildrenCollapsible(False)

        self._list_panel = TemplateListPanel(templates_store)
        self._list_panel.setMinimumWidth(260)
        splitter.addWidget(self._list_panel)

        self._preview_panel = TemplatePreviewPanel(characters_store)
        self._editor_panel = TemplateEditorPanel()
        self._right_stack = QStackedWidget()
        self._right_stack.addWidget(self._preview_panel)
        self._right_stack.addWidget(self._editor_panel)
        splitter.addWidget(self._right_stack)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([300, 800])
        layout.addWidget(splitter, 1)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close_btn = QPushButton("Закрыть")
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(self.close)
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)

    def _connect(self) -> None:
        self._list_panel.selection_changed.connect(self._preview_panel.set_template)
        self._list_panel.add_requested.connect(self._on_add)
        self._list_panel.edit_requested.connect(self._on_edit)
        self._editor_panel.save_requested.connect(self._on_save)
        self._editor_panel.cancel_requested.connect(self._on_cancel)
        self._preview_panel.set_template(self._list_panel.current())

    # ---------------------------------------------------------- публичный API

    def set_editor(self, editor) -> None:
        self._preview_panel.set_editor(editor)

    def set_prompt_key(self, prompt_key: str) -> None:
        self._preview_panel.set_prompt_key(prompt_key)

    # ---------------------------------------------------------- режимы

    def _enter_editor(
            self,
            name: str,
            text: str,
            gender_vars: dict,
            original_name: str | None,
    ) -> None:
        self._editing_original_name = original_name
        self._editor_panel.set_template(name, text, gender_vars)
        self._list_panel.setEnabled(False)
        self._right_stack.setCurrentWidget(self._editor_panel)

    def _leave_editor(self) -> None:
        self._editing_original_name = None
        self._list_panel.setEnabled(True)
        self._right_stack.setCurrentWidget(self._preview_panel)

    # ---------------------------------------------------------- обработчики

    def _on_add(self) -> None:
        self._enter_editor("", "", {}, original_name=None)

    def _on_edit(self, template: dict) -> None:
        self._enter_editor(
            template["name"],
            template["text"],
            template.get("gender_vars", {}),
            original_name=template["name"],
        )

    def _on_cancel(self) -> None:
        self._leave_editor()

    def _on_save(self, name: str, text: str, gender_vars) -> None:
        gender_vars = dict(gender_vars) if gender_vars else {}
        if self._editing_original_name is None:
            if not self._store.add(name, text, gender_vars):
                QMessageBox.warning(
                    self, "Ошибка", f"Шаблон с именем '{name}' уже существует."
                )
                return
        else:
            if not self._store.update(self._editing_original_name, name, text, gender_vars):
                QMessageBox.warning(
                    self, "Ошибка", f"Не удалось сохранить: имя '{name}' уже занято."
                )
                return
        self._leave_editor()
        self._list_panel.refresh(select_name=name)

    # ---------------------------------------------------------- Esc

    def showEvent(self, event) -> None:
        """Сбрасывает режим редактора при повторном открытии попапа."""
        super().showEvent(event)
        if self._right_stack.currentWidget() is self._editor_panel:
            self._leave_editor()

    def keyPressEvent(self, event) -> None:
        """Esc в редакторе — отмена; в предпросмотре — закрытие."""
        if event.key() == Qt.Key.Key_Escape:
            if self._right_stack.currentWidget() is self._editor_panel:
                self._on_cancel()
                return
        super().keyPressEvent(event)
