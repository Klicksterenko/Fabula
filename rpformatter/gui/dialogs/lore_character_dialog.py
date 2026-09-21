from __future__ import annotations

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget, QFrame, QGridLayout,
)

from rpformatter.core.models.settings_prompts_store import LoreCharacter
from rpformatter.gui.theme import CHARACTER_EDITOR_DIALOG_QSS


# Сентинел для "дата не указана". Значение выбрано достаточно ранним, чтобы
# реальные даты рождения (19-20 век) в него не попали, но QDateEdit его понимал.
_EMPTY_DATE = QDate(1800, 1, 1)


class LoreCharacterDialog(QDialog):
    """Карточка одного персонажа лорбука: имя, дата, пол, заметки, флаг ПК."""

    def __init__(
        self,
        character: LoreCharacter | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(
            "Персонаж" if character is None else f"Персонаж — {character.full_name}"
        )
        self.setMinimumWidth(560)
        self.resize(640, 620)
        self.setStyleSheet(CHARACTER_EDITOR_DIALOG_QSS)

        self._setup_ui()
        if character is not None:
            self._load_from(character)

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 22)
        root.setSpacing(18)

        # ----- Заголовок -----
        title = QLabel("Карточка персонажа")
        title.setObjectName("DialogTitle")
        root.addWidget(title)

        accent = QFrame()
        accent.setObjectName("TitleAccent")
        accent.setFrameShape(QFrame.Shape.HLine)
        accent.setFixedHeight(1)
        root.addWidget(accent)

        root.addSpacing(2)

        # ----- Сетка 2x2: имя/фамилия, дата/пол -----
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        def field_label(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setObjectName("FieldLabel")
            return lbl

        self.first_name_edit = QLineEdit()
        self.first_name_edit.setPlaceholderText("Например, Кристина")
        grid.addWidget(field_label("ИМЯ"), 0, 0)
        grid.addWidget(self.first_name_edit, 1, 0)

        self.last_name_edit = QLineEdit()
        self.last_name_edit.setPlaceholderText("Например, Мракс")
        grid.addWidget(field_label("ФАМИЛИЯ"), 0, 1)
        grid.addWidget(self.last_name_edit, 1, 1)

        self.birth_date_edit = QDateEdit()
        self.birth_date_edit.setCalendarPopup(True)
        self.birth_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.birth_date_edit.setMinimumDate(_EMPTY_DATE)
        self.birth_date_edit.setSpecialValueText("— не указана")
        self.birth_date_edit.setDate(_EMPTY_DATE)
        grid.addWidget(field_label("ДАТА РОЖДЕНИЯ"), 2, 0)
        grid.addWidget(self.birth_date_edit, 3, 0)

        self.gender_combo = QComboBox()
        self.gender_combo.addItem("Не указан", "")
        self.gender_combo.addItem("Мужской", "male")
        self.gender_combo.addItem("Женский", "female")
        self.gender_combo.addItem("Другой", "other")
        grid.addWidget(field_label("ПОЛ"), 2, 1)
        grid.addWidget(self.gender_combo, 3, 1)

        root.addLayout(grid)

        # ----- Чекбокс -----
        self.is_player_check = QCheckBox("Управляемый персонаж")
        self.is_player_check.setToolTip(
            "Управляемые персонажи появляются в панели слева и имеют одежду/инвентарь."
        )
        root.addWidget(self.is_player_check)

        root.addSpacing(4)

        # ----- Секция "Заметки" -----
        notes_accent = QFrame()
        notes_accent.setObjectName("TitleAccent")
        notes_accent.setFrameShape(QFrame.Shape.HLine)
        notes_accent.setFixedHeight(1)
        root.addWidget(notes_accent)

        notes_label = QLabel("Заметки")
        notes_label.setObjectName("SectionTitle")
        root.addWidget(notes_label)

        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText(
            "Биография, характер, связи, цели, важные детали…"
        )
        self.notes_edit.setMinimumHeight(180)
        root.addWidget(self.notes_edit, stretch=1)

        # ----- Кнопки -----
        root.addSpacing(4)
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

        self.first_name_edit.setFocus()

    def _load_from(self, c: LoreCharacter) -> None:
        self.first_name_edit.setText(c.first_name)
        self.last_name_edit.setText(c.last_name)

        if c.birth_date:
            d = QDate.fromString(c.birth_date, "yyyy-MM-dd")
            self.birth_date_edit.setDate(d if d.isValid() else _EMPTY_DATE)
        else:
            self.birth_date_edit.setDate(_EMPTY_DATE)

        idx = self.gender_combo.findData(c.gender)
        self.gender_combo.setCurrentIndex(idx if idx >= 0 else 0)

        self.is_player_check.setChecked(bool(c.is_player_character))
        self.notes_edit.setPlainText(c.notes)

    def _on_accept(self) -> None:
        if not self.first_name_edit.text().strip() and not self.last_name_edit.text().strip():
            QMessageBox.warning(
                self, "Ошибка", "Укажите хотя бы имя или фамилию."
            )
            return
        self.accept()

    def get_character(self) -> LoreCharacter:
        d = self.birth_date_edit.date()
        birth_date = "" if d == _EMPTY_DATE else d.toString("yyyy-MM-dd")

        return LoreCharacter(
            first_name=self.first_name_edit.text().strip(),
            last_name=self.last_name_edit.text().strip(),
            birth_date=birth_date,
            gender=str(self.gender_combo.currentData() or ""),
            notes=self.notes_edit.toPlainText(),
            is_player_character=self.is_player_check.isChecked(),
        )
