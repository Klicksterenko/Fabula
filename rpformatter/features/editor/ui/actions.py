from __future__ import annotations

from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QPlainTextEdit,
    QTextEdit,
    QVBoxLayout,
)

from ..domain.actions import (
    InsertionTemplate,
    action_template,
    advanced_speech_template,
    ooc_template,
    quote_text,
    speech_template,
)


def insert_text(editor: QTextEdit, text: str, cursor_offset: int = 0) -> None:
    """Вставляет текст с учётом пустых строк и позиции курсора."""
    if not text.strip():
        return

    cursor = editor.textCursor()
    cursor.beginEditBlock()

    if cursor.position() > 0:
        cursor.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.KeepAnchor, 2)
        prev_chars = cursor.selectedText()
        cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.MoveAnchor)
        if prev_chars != "\n\n":
            if cursor.positionInBlock() != 0:
                cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
            cursor.insertText("\n\n")

    insert_pos = cursor.position()
    cursor.insertText(text)

    if cursor_offset:
        cursor.setPosition(insert_pos + cursor_offset, QTextCursor.MoveMode.MoveAnchor)

    cursor.endEditBlock()
    editor.setTextCursor(cursor)
    editor.ensureCursorVisible()


def _apply_template(editor: QTextEdit, template: InsertionTemplate) -> None:
    insert_text(editor, template.text, cursor_offset=template.cursor_offset)


def insert_action(editor: QTextEdit, current_character: str) -> None:
    _apply_template(editor, action_template(current_character))


def insert_speech(editor: QTextEdit, current_character: str) -> None:
    _apply_template(editor, speech_template(current_character))


def insert_advanced_speech(editor: QTextEdit, current_character: str) -> None:
    _apply_template(editor, advanced_speech_template(current_character))


def insert_ooc(editor: QTextEdit) -> None:
    _apply_template(editor, ooc_template())


def insert_quote(editor: QTextEdit) -> None:
    dialog = QDialog(editor)
    dialog.setWindowTitle("Вставить цитату")
    dialog.setFixedSize(500, 350)

    layout = QVBoxLayout(dialog)
    text_edit = QPlainTextEdit()
    text_edit.setStyleSheet("font-size: 20px;")
    layout.addWidget(text_edit)

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)

    if dialog.exec() != QDialog.DialogCode.Accepted:
        return
    raw = text_edit.toPlainText().strip()
    if not raw:
        return

    quoted = quote_text(raw) + "\n\n"
    insert_text(editor, quoted, cursor_offset=len(quoted))
