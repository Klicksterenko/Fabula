from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTextEdit,
)

from rpformatter.gui.theme import ITEM_EDITOR_DIALOG_QSS


class ItemEditorDialog(QDialog):
    """Диалог редактирования одного предмета одежды."""

    def __init__(self, item: dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Предмет одежды" if item else "Новый предмет одежды")
        self.setMinimumWidth(460)
        self.setStyleSheet(ITEM_EDITOR_DIALOG_QSS)

        layout = QFormLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        self.category_combo = QComboBox()
        self.category_combo.addItems(["Головной убор", "Верх", "Низ", "Обувь", "Аксессуары", "Другое"])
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

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def get_item(self) -> dict:
        return {
            "category": self.category_combo.currentText(),
            "name": self.name_edit.text().strip(),
            "description": self.desc_edit.toPlainText().strip(),
        }