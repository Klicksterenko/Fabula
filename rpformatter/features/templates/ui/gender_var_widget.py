"""Виджет ``{GenderVarN}`` в редакторе шаблона.

Автор шаблона один раз задаёт мужской и женский варианты. При
использовании шаблона вариант выбирается автоматически по полу
персонажа — пользователю ничего вводить не нужно.
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget


class GenderVarEditorWidget(QWidget):
    """Пара «Муж./Жен.» для одного ``{GenderVarN}``."""

    def __init__(
            self,
            name: str,
            male: str = "",
            female: str = "",
            parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._name = name
        self._build_ui(male, female)

    def _build_ui(self, male: str, female: str) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(4)

        header = QLabel(f"{{{self._name}}}")
        header.setObjectName("GenderVarHeader")
        layout.addWidget(header)

        male_row = QHBoxLayout()
        male_row.setSpacing(6)
        male_label = QLabel("Муж.:")
        male_label.setFixedWidth(40)
        male_row.addWidget(male_label)
        self._male = QLineEdit(male)
        self._male.setPlaceholderText("Мужской вариант")
        male_row.addWidget(self._male, 1)
        layout.addLayout(male_row)

        female_row = QHBoxLayout()
        female_row.setSpacing(6)
        female_label = QLabel("Жен.:")
        female_label.setFixedWidth(40)
        female_row.addWidget(female_label)
        self._female = QLineEdit(female)
        self._female.setPlaceholderText("Женский вариант")
        female_row.addWidget(self._female, 1)
        layout.addLayout(female_row)

    def name(self) -> str:
        return self._name

    def male_text(self) -> str:
        return self._male.text()

    def female_text(self) -> str:
        return self._female.text()
