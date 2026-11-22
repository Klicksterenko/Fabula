"""Карточка одного персонажа лорбука.

Открывается из
:class:`~rpformatter.features.settings.ui.settings_manager.lore_section.LoreSection`
при добавлении или редактировании персонажа. Возвращает объект
:class:`~rpformatter.core.stores.settings_prompts_store.LoreCharacter`
с заполненными полями.

Помимо текстовых данных, карточка позволяет задать ссылку на аватар
персонажа. Эта ссылка передается в WebView DeepSeek и используется
JS-скриптом для отображения картинки рядом с репликами персонажа.

Диалог не зависит от конкретного сеттинга: он работает с одним
персонажем. Привязка к сеттингу — задача вызывающего кода.
"""

from __future__ import annotations

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget, QFrame, QGridLayout,
)

from rpformatter.app.theme import CHARACTER_EDITOR_DIALOG_QSS
from rpformatter.core.stores.settings_prompts_store import LoreCharacter

# Сентинел для "дата не указана". Значение выбрано достаточно ранним,
# чтобы покрыть любые исторические или фэнтезийные сеттинги (вплоть до 1000 года).
_EMPTY_DATE = QDate(1000, 1, 1)
"""Сентинел для «дата не указана».

:class:`~PySide6.QtWidgets.QDateEdit` не поддерживает пустое значение
напрямую, поэтому приходится использовать магическую дату. 1000 год
достаточно ранний, чтобы покрыть почти любые исторические сеттинги, 
но всё ещё валидный для QDateEdit.

Когда пользователь выбирает :data:`_EMPTY_DATE` — это трактуется
как «дата не указана» и сохраняется пустой строкой в поле
``birth_date``.
"""


class LoreCharacterDialog(QDialog):
    """Карточка одного персонажа лорбука: имя, дата, пол, аватар, заметки.

    Поля:

    - **Имя** и **фамилия** — раздельно. Хотя бы одно должно быть
      заполнено (проверяется при сохранении).
    - **Дата рождения** — календарное поле с поддержкой пустого
      значения через :data:`_EMPTY_DATE`.
    - **Пол** — выпадающий список с четырьмя вариантами, включая
      «Не указан».
    - **Ссылка на аватар** — URL картинки, которая будет отображаться
      в WebView DeepSeek рядом с сообщениями этого персонажа.
    - **Управляемый персонаж** — флаг, попадает в
      :attr:`LoreCharacter.is_player_character`.
    - **Заметки** — многострочное текстовое поле.
    """

    def __init__(
            self,
            character: LoreCharacter | None = None,
            parent: QWidget | None = None,
    ) -> None:
        """Создаёт карточку в режиме создания или редактирования.

        Args:
            character: Существующий персонаж для редактирования.
                Если ``None`` — режим создания, поля пустые.
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self.setWindowTitle(
            "Персонаж" if character is None else f"Персонаж — {character.full_name}"
        )
        self.setMinimumWidth(560)
        self.resize(640, 740)
        self.setStyleSheet(CHARACTER_EDITOR_DIALOG_QSS)

        self._setup_ui()
        if character is not None:
            self._load_from(character)

    def _setup_ui(self) -> None:
        """Собирает форму карточки.

        Раскладка сверху вниз:

        1. Заголовок «Карточка персонажа» с акцентной линией.
        2. Сетка 2×N: имя/фамилия, псевдонимы, дата/пол, ссылка на аватар.
        3. Чекбокс «Управляемый персонаж».
        4. Разделитель и заголовок секции «Заметки».
        5. Многострочное поле заметок.
        6. Кнопки «Сохранить» и «Отмена».
        """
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

        # ----- Сетка: имя/фамилия, дата/пол, аватар -----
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

        self.aliases_edit = QLineEdit()
        self.aliases_edit.setPlaceholderText("Например: Джонни, Мистер Смит, Кэп")
        grid.addWidget(field_label("ПСЕВДОНИМЫ"), 2, 0, 1, 2)
        grid.addWidget(self.aliases_edit, 3, 0, 1, 2)

        hint = QLabel(
            "Другие варианты имени через запятую — "
            "по ним тоже срабатывает подстановка URL и аватаров."
        )
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        grid.addWidget(hint, 4, 0, 1, 2)

        # --- Дата / Пол (строки 5–6) ---
        self.birth_date_edit = QDateEdit()
        self.birth_date_edit.setCalendarPopup(True)
        self.birth_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.birth_date_edit.setMinimumDate(_EMPTY_DATE)
        self.birth_date_edit.setSpecialValueText("— не указана")
        self.birth_date_edit.setDate(_EMPTY_DATE)
        grid.addWidget(field_label("ДАТА РОЖДЕНИЯ"), 5, 0)
        grid.addWidget(self.birth_date_edit, 6, 0)

        self.gender_combo = QComboBox()
        self.gender_combo.addItem("Не указан", "")
        self.gender_combo.addItem("Мужской", "male")
        self.gender_combo.addItem("Женский", "female")
        self.gender_combo.addItem("Другой", "other")
        grid.addWidget(field_label("ПОЛ"), 5, 1)
        grid.addWidget(self.gender_combo, 6, 1)

        # --- Аватар (строки 7–8) ---
        self.avatar_url_edit = QLineEdit()
        self.avatar_url_edit.setPlaceholderText("https://example.com/avatar.jpg")
        grid.addWidget(field_label("ССЫЛКА НА АВАТАР"), 7, 0, 1, 2)
        grid.addWidget(self.avatar_url_edit, 8, 0, 1, 2)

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
        self.notes_edit.setMinimumHeight(160)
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
        """Заполняет поля из существующего персонажа.

        Дата парсится из ISO-строки. Если строка пустая или невалидная,
        поле показывает :data:`_EMPTY_DATE` (то есть «не указана»).

        Ссылка на аватар читается через ``getattr`` для обратной
        совместимости со старыми сохранениями, где этого поля
        ещё не было.

        Args:
            c: Персонаж для редактирования.
        """
        self.first_name_edit.setText(c.first_name)
        self.last_name_edit.setText(c.last_name)
        self.aliases_edit.setText(", ".join(c.aliases))

        if c.birth_date:
            d = QDate.fromString(c.birth_date, "yyyy-MM-dd")
            self.birth_date_edit.setDate(d if d.isValid() else _EMPTY_DATE)
        else:
            self.birth_date_edit.setDate(_EMPTY_DATE)

        idx = self.gender_combo.findData(c.gender)
        self.gender_combo.setCurrentIndex(idx if idx >= 0 else 0)

        self.avatar_url_edit.setText(getattr(c, "avatar_url", ""))
        self.is_player_check.setChecked(bool(c.is_player_character))
        self.notes_edit.setPlainText(c.notes)

    def _on_accept(self) -> None:
        """Проверяет минимальные требования и закрывает диалог.

        Проверка одна: хотя бы одно из полей «имя» и «фамилия» должно
        быть непустым. Если оба пустые — показывает предупреждение и
        не закрывается.

        Всё остальное (дата, пол, аватар, заметки) может быть пустым —
        персонажа можно создать даже без этих данных.
        """
        if not self.first_name_edit.text().strip() and not self.last_name_edit.text().strip():
            QMessageBox.warning(
                self, "Ошибка", "Укажите хотя бы имя или фамилию."
            )
            return
        self.accept()

    def get_character(self) -> LoreCharacter:
        """Собирает данные из полей в объект персонажа.

        Псевдонимы парсятся из строки через запятую, обрезаются,
        дедуплицируются и отбрасываются, если совпадают с полным
        именем — хранить «Кристина» как псевдоним «Кристины» смысла нет.
        """
        first = self.first_name_edit.text().strip()
        last = self.last_name_edit.text().strip()
        full_name = " ".join(p for p in (first, last) if p)

        seen: set[str] = {full_name} if full_name else set()
        aliases: list[str] = []
        for part in self.aliases_edit.text().split(","):
            value = part.strip()
            if value and value not in seen:
                seen.add(value)
                aliases.append(value)

        d = self.birth_date_edit.date()
        birth_date = "" if d == _EMPTY_DATE else d.toString("yyyy-MM-dd")

        return LoreCharacter(
            first_name=first,
            last_name=last,
            birth_date=birth_date,
            gender=str(self.gender_combo.currentData() or ""),
            notes=self.notes_edit.toPlainText(),
            is_player_character=self.is_player_check.isChecked(),
            avatar_url=self.avatar_url_edit.text().strip(),
            aliases=aliases,
        )
