"""Применение шаблонов вставки к виджету редактора.

Модуль — UI-обёртка над доменом
:mod:`rpformatter.features.editor.domain.actions`. Домен решает, **что**
вставить и куда поставить курсор; здесь — **как** это сделать через
:class:`~PySide6.QtGui.QTextCursor`.

Помимо шаблонов, модуль содержит общий вставщик
:func:`~rpformatter.features.editor.ui.actions.insert_text`, которым
пользуются и редактор, и переводчик. Логика вставки одна и та же:
добавить разделитель абзацев, если курсор не в начале документа и
перед ним нет пустой строки, потом вставить текст и опционально
сместить курсор внутрь шаблона.
"""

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
    """Вставляет текст с учётом пустых строк и позиции курсора.

    Перед вставкой проверяет, нужно ли добавить разделитель абзацев:

    - Если курсор в самом начале документа — разделитель не нужен.
    - Если перед курсором уже стоит ``\\n\\n`` — тоже не нужен.
    - Иначе разделитель добавляется, чтобы новая вставка не
      приклеилась к предыдущему абзацу.

    Вся операция обёрнута в :meth:`QTextCursor.beginEditBlock` — так
    отмена через :kbd:`Ctrl+Z` вернёт и разделитель, и текст за одно
    нажатие, а не за два.

    Args:
        editor: Виджет редактора.
        text: Текст для вставки. Пустая строка или строка из пробелов
            игнорируется.
        cursor_offset: Смещение курсора от начала вставки. Если больше
            нуля, курсор встанет внутрь вставленного текста (например,
            между звёздочками в шаблоне действия).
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

    insert_pos = cursor.position()
    cursor.insertText(text)

    if cursor_offset:
        cursor.setPosition(insert_pos + cursor_offset, QTextCursor.MoveMode.MoveAnchor)

    cursor.endEditBlock()
    editor.setTextCursor(cursor)
    editor.ensureCursorVisible()


def _apply_template(editor: QTextEdit, template: InsertionTemplate) -> None:
    """Применяет готовый шаблон к редактору.

    Тонкая обёртка над :func:`insert_text`: разворачивает поля
    :class:`~rpformatter.features.editor.domain.actions.InsertionTemplate`
    в аргументы функции.

    Args:
        editor: Виджет редактора.
        template: Шаблон из домена.
    """
    insert_text(editor, template.text, cursor_offset=template.cursor_offset)


def insert_action(editor: QTextEdit, current_character: str) -> None:
    """Вставляет шаблон действия: ``* Имя  *``.

    Имя берётся первым словом от ``current_character`` — фамилия
    в действии не нужна. Курсор встаёт между звёздочками.

    Args:
        editor: Виджет редактора.
        current_character: Полное имя активного персонажа.
    """
    _apply_template(editor, action_template(current_character))


def insert_speech(editor: QTextEdit, current_character: str) -> None:
    """Вставляет шаблон реплики: ``Имя:`` плюс пробел в конце.

    Курсор встаёт в конец. Если имя персонажа пустое, домен подставит
    заглушку «Незнакомец».

    Args:
        editor: Виджет редактора.
        current_character: Полное имя активного персонажа.
    """
    _apply_template(editor, speech_template(current_character))


def insert_advanced_speech(editor: QTextEdit, current_character: str) -> None:
    """Вставляет шаблон расширенной реплики: ``Имя ():`` плюс пробел.

    Пустые скобки после имени — для уточнения чувств, тембра,
    ощущений. Курсор встаёт в конец, а не внутрь скобок: по опыту
    большинство реплик печатаются сразу, а к скобкам возвращаются
    реже.

    Args:
        editor: Виджет редактора.
        current_character: Полное имя активного персонажа.
    """
    _apply_template(editor, advanced_speech_template(current_character))


def insert_ooc(editor: QTextEdit) -> None:
    """Вставляет шаблон заметки вне персонажа: ``[ OOC:  ]``.

    Курсор встаёт после ``OOC:`` и перед закрывающей скобкой — на
    место текста заметки.

    Args:
        editor: Виджет редактора.
    """
    _apply_template(editor, ooc_template())


def insert_quote(editor: QTextEdit) -> None:
    """Открывает диалог ввода и вставляет цитату.

    Диалог — простой :class:`~PySide6.QtWidgets.QDialog` с
    многострочным полем ввода. Введённый текст префиксуется символом
    ``❝`` в каждой строке через
    :func:`~rpformatter.features.editor.domain.actions.quote_text`,
    потом к нему добавляются две пустые строки в конце — чтобы
    следующая вставка не приклеилась.

    Если пользователь отменил ввод или оставил поле пустым — ничего
    не происходит.

    Args:
        editor: Виджет редактора.
    """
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
