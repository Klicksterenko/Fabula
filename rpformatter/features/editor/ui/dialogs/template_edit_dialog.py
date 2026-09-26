"""Диалог создания и редактирования шаблона текста.

Используется вкладкой «Управление» попапа шаблонов
(:class:`~rpformatter.features.templates.ui.manage_tab.ManageTemplatesTab`).
Возвращает пару «название, текст» через :meth:`TemplateEditDialog.get_data`.
Плейсхолдеры ``{CurrentCharacter}`` и ``{CharacterN}`` документированы
прямо в диалоге, чтобы пользователь видел, что можно подставлять,
не открывая мануал.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QLineEdit, QTextEdit, QDialogButtonBox
)

from rpformatter.app.theme import TEMPLATE_DIALOG_QSS


class TemplateEditDialog(QDialog):
    """Форма редактирования одного шаблона.

    Диалог не валидирует пустое название — это делает вызывающий
    код (см. :meth:`~rpformatter.features.templates.ui.manage_tab.ManageTemplatesTab._add`).
    Такое разделение позволяет использовать диалог и в сценарии
    редактирования, где пользователь может временно оставить название
    пустым, чтобы вернуться к нему позже.
    """

    def __init__(self, name: str = "", text: str = "", parent=None):
        """Создаёт диалог в режиме создания или редактирования.

        Args:
            name: Начальное название. Пустая строка — режим создания.
            text: Начальный текст шаблона.
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self.setWindowTitle("Шаблон")
        self.resize(500, 400)
        self.setStyleSheet(TEMPLATE_DIALOG_QSS)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Название:"))
        self.name_edit = QLineEdit(name)
        layout.addWidget(self.name_edit)

        layout.addWidget(QLabel("Текст:"))
        self.text_edit = QTextEdit()
        self.text_edit.setPlainText(text)
        layout.addWidget(self.text_edit)

        info_label = QLabel(
            "Вы можете использовать переменные:\n"
            "{CurrentCharacter} – текущий персонаж\n"
            "{Character}, {Character2}, … – выбор другого персонажа"
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #888888; font-size: 11px; margin-top: 5px;")
        layout.addWidget(info_label)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        # Назначаем стили кнопкам
        ok_button = buttons.button(QDialogButtonBox.Ok)
        cancel_button = buttons.button(QDialogButtonBox.Cancel)
        if ok_button:
            ok_button.setObjectName("PrimaryButton")
        if cancel_button:
            cancel_button.setObjectName("SecondaryButton")

        layout.addWidget(buttons)

    def get_data(self) -> tuple[str, str]:
        """Возвращает введённые данные.

        Название обрезается по краям, текст — нет: пробелы внутри
        шаблона могут быть смысловыми (например, отступы в
        многострочном шаблоне).

        Returns:
            Кортеж ``(название, текст)``.
        """
        return self.name_edit.text().strip(), self.text_edit.toPlainText()
