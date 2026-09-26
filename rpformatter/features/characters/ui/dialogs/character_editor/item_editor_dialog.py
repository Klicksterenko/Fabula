"""Диалог редактирования одного предмета одежды.

Открывается из :class:`~rpformatter.features.characters.ui.dialogs.character_editor.dialog.CharacterEditorDialog`
при создании или редактировании предмета в гардеробе. Возвращает
пользовательский ввод через :meth:`ItemEditorDialog.get_item`.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QTextEdit,
)

from rpformatter.app.theme import ITEM_EDITOR_DIALOG_QSS
from rpformatter.features.characters.domain.outfit import CATEGORY_ORDER_LIST


class ItemEditorDialog(QDialog):
    """Форма создания или редактирования предмета одежды.

    Три поля: категория (из фиксированного списка), название и
    описание. Категории — из
    :data:`~rpformatter.features.characters.domain.outfit.CATEGORY_ORDER_LIST`,
    поэтому набор совпадает с тем, что используется в сортировке наряда.

    Диалог не валидирует пустое название — это делает вызывающий код
    (:class:`~rpformatter.features.characters.ui.dialogs.character_editor.dialog.CharacterEditorDialog`),
    чтобы решение об ошибке было в одном месте.
    """

    def __init__(self, item: dict | None = None, parent=None):
        """Открывает диалог в режиме создания или редактирования.

        Args:
            item: Существующий предмет для редактирования. Если ``None``,
                поля пустые, а заголовок — «Новый предмет одежды».
            parent: Родительский виджет для модальности.
        """
        super().__init__(parent)
        self.setWindowTitle("Предмет одежды" if item else "Новый предмет одежды")
        self.setMinimumWidth(460)
        self.setStyleSheet(ITEM_EDITOR_DIALOG_QSS)

        layout = QFormLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        self.category_combo = QComboBox()
        self.category_combo.addItems(CATEGORY_ORDER_LIST)
        layout.addRow("Категория:", self.category_combo)

        self.name_edit = QLineEdit()
        layout.addRow("Название:", self.name_edit)

        self.desc_edit = QTextEdit()
        self.desc_edit.setMaximumHeight(140)
        layout.addRow("Описание:", self.desc_edit)

        if item:
            self.category_combo.setCurrentText(item.get("category", "Другое"))
            self.name_edit.setText(item.get("name", ""))
            self.desc_edit.setPlainText(item.get("description", ""))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def get_item(self) -> dict:
        """Собирает введённые данные в предмет одежды.

        Строковые поля обрезаются по краям. Формат совпадает с тем,
        что ожидает
        :class:`~rpformatter.features.characters.ui.dialogs.character_editor.model.CharacterEditorModel`.

        Returns:
            Словарь с ключами ``category``, ``name``, ``description``.
        """
        return {
            "category": self.category_combo.currentText(),
            "name": self.name_edit.text().strip(),
            "description": self.desc_edit.toPlainText().strip(),
        }
