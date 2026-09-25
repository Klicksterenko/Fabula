from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.stores.settings_prompts_store import StoryNote
from rpformatter.app.theme import CHARACTER_EDITOR_DIALOG_QSS


class StoryNoteDialog(QDialog):
    """Диалог одной сюжетной заметки: название + многострочный текст."""

    def __init__(
        self,
        note: StoryNote | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(
            "Заметка" if note is None else f"Заметка — {note.title or 'без названия'}"
        )
        self.setMinimumWidth(600)
        self.resize(720, 620)
        self.setStyleSheet(CHARACTER_EDITOR_DIALOG_QSS)

        self._setup_ui()
        if note is not None:
            self._load_from(note)

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 22)
        root.setSpacing(14)

        title = QLabel("Сюжетная заметка")
        title.setObjectName("DialogTitle")
        root.addWidget(title)

        name_lbl = QLabel("НАЗВАНИЕ")
        name_lbl.setObjectName("FieldLabel")
        root.addWidget(name_lbl)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText(
            "Например, «Экспеллиармус», «Поместье Мракс», «Орден Феникса»"
        )
        root.addWidget(self.title_edit)

        body_lbl = QLabel("ТЕКСТ")
        body_lbl.setObjectName("FieldLabel")
        root.addWidget(body_lbl)

        self.body_edit = QPlainTextEdit()
        self.body_edit.setPlaceholderText(
            "Полное описание: эффекты, ограничения, история, важные детали…"
        )
        root.addWidget(self.body_edit, stretch=1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if save_btn:
            save_btn.setText("Сохранить")
            save_btn.setObjectName("PrimaryButton")
        if cancel_btn:
            cancel_btn.setText("Отмена")
            cancel_btn.setObjectName("SecondaryButton")
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.title_edit.setFocus()

    def _load_from(self, note: StoryNote) -> None:
        self.title_edit.setText(note.title)
        self.body_edit.setPlainText(note.body)

    def _on_accept(self) -> None:
        if not self.title_edit.text().strip():
            QMessageBox.warning(self, "Ошибка", "Укажите название заметки.")
            return
        self.accept()

    def get_note(self) -> StoryNote:
        return StoryNote(
            title=self.title_edit.text().strip(),
            body=self.body_edit.toPlainText(),
        )