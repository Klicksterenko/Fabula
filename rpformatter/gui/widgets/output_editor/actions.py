from __future__ import annotations

import easyaccess as ea

from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QTextEdit, QDialog, QVBoxLayout, QPlainTextEdit, QDialogButtonBox


def selected_character_name(current_character: str) -> str:
    """Возвращает имя персонажа без фамилии (первое слово)."""
    return (ea.if_(lambda s: bool(s))
            .then(ea.s().split(" ").index(0))
            .else_("")
            .from_(current_character))


def insert_text(editor: QTextEdit, text: str, cursor_offset: int = 0) -> None:
    """
    Вставляет текст в редактор с учётом отступов и позиции курсора.

    :param editor: текстовый редактор, наследник QTextEdit
    :param text: текст для вставки
    :param cursor_offset: смещение курсора от начала вставленного текста
    """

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
    else:
        pass

    insert_pos = cursor.position()
    cursor.insertText(text)

    if cursor_offset:
        cursor.setPosition(insert_pos + cursor_offset, QTextCursor.MoveMode.MoveAnchor)

    cursor.endEditBlock()
    editor.setTextCursor(cursor)
    editor.ensureCursorVisible()


def insert_action(editor: QTextEdit, current_character: str) -> None:
    """Вставляет шаблон действия: * Имя  *"""
    name = selected_character_name(current_character)
    insert_text(editor, f"* {name}  *", cursor_offset=3 + len(name))


def insert_speech(editor: QTextEdit, current_character: str) -> None:
    """Вставляет шаблон реплики: Имя: """
    name = current_character or "Незнакомец"
    insert_text(editor, f"{name}: ", cursor_offset=len(name) + 2)


def insert_advanced_speech(editor: QTextEdit, current_character: str) -> None:
    """Вставляет расширенный шаблон реплики: Имя (): """
    name = current_character or "Незнакомец"
    insert_text(editor, f"{name} (): ", cursor_offset=len(name) + 2)


def insert_ooc(editor: QTextEdit) -> None:
    """Вставляет заметку вне персонажа: [ OOC:  ]"""
    insert_text(editor, "[ OOC:  ]", cursor_offset=7)


def insert_quote(editor: QTextEdit) -> None:
    dialog = QDialog(editor)
    dialog.setWindowTitle("Вставить цитату")
    dialog.setFixedSize(500, 350)

    layout = QVBoxLayout(dialog)

    text_edit = QPlainTextEdit()
    text_edit.setStyleSheet('font-size: 20px;')
    layout.addWidget(text_edit)

    button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    button_box.accepted.connect(dialog.accept)
    button_box.rejected.connect(dialog.reject)
    layout.addWidget(button_box)

    if dialog.exec() == QDialog.Accepted:
        text = text_edit.toPlainText().strip()
        if text:
            quoted: str = (ea.s()
                           .splitlines()
                           .prepend("❝ ")
                           .join('\n')
                           .from_(text))
            insert_text(editor, quoted + "\n\n", cursor_offset=len(quoted + "\n\n"))
