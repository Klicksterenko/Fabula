"""Правая панель в режиме создания/редактирования шаблона."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from rpformatter.features.templates.domain.placeholders import (
    EDITOR_PLACEHOLDER_BUTTONS,
    extract_gender_var_placeholders,
)
from rpformatter.features.templates.ui.gender_var_widget import GenderVarEditorWidget


class TemplateEditorPanel(QWidget):
    """Инлайн-редактор шаблона с гендерными вариантами."""

    save_requested = Signal(str, str, object)  # name, text, gender_vars
    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("EditorPanel")
        self._gender_vars: dict[str, GenderVarEditorWidget] = {}
        self._build_ui()
        self._install_shortcuts()

    # ---------------------------------------------------------- публичное

    def set_template(self, name: str, text: str, gender_vars: dict | None = None) -> None:
        """Загружает шаблон в редактор.

        Args:
            name: Название шаблона (пустая строка — новый).
            text: Текст с плейсхолдерами.
            gender_vars: Карта ``{GenderVarN: {"male": ..., "female": ...}}``.
                Если ``None`` или в тексте есть плейсхолдер, которого нет
                в карте — создаётся пустой виджет.
        """
        self._name.setText(name)
        self._text.blockSignals(True)
        self._text.setPlainText(text)
        self._text.blockSignals(False)

        self._clear_gender_vars()
        for var_name, variants in (gender_vars or {}).items():
            self._create_gender_var(var_name, variants or {})
        # Синхронизирует с фактическим текстом: дорисует недостающие,
        # спрячет лишние и обновит видимость секции.
        self._on_text_changed()

        self._name.setFocus()
        self._name.selectAll()

    def get_data(self) -> tuple[str, str, dict]:
        """Возвращает ``(name, text, gender_vars)``.

        ``gender_vars`` включает только те плейсхолдеры, что реально
        присутствуют в тексте — «мусор» от удалённых вставок в стор
        не пишется.
        """
        text = self._text.toPlainText()
        used = set(extract_gender_var_placeholders(text))
        gender_vars: dict[str, dict[str, str]] = {}
        for var_name, widget in self._gender_vars.items():
            if var_name in used:
                gender_vars[var_name] = {
                    "male": widget.male_text(),
                    "female": widget.female_text(),
                }
        return self._name.text().strip(), text, gender_vars

    # ---------------------------------------------------------- UI

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_row.addWidget(QLabel("Название:"))
        self._name = QLineEdit()
        self._name.setPlaceholderText("Например, «Приветствие»")
        name_row.addWidget(self._name, 1)
        layout.addLayout(name_row)

        layout.addWidget(QLabel("Текст шаблона:"))
        self._text = QPlainTextEdit()
        self._text.setPlaceholderText("Введите текст, используйте плейсхолдеры ниже...")
        self._text.textChanged.connect(self._on_text_changed)
        layout.addWidget(self._text, 1)

        layout.addWidget(QLabel("Вставить плейсхолдер:"))
        chips = QHBoxLayout()
        chips.setSpacing(6)
        for placeholder, tip in EDITOR_PLACEHOLDER_BUTTONS:
            btn = QPushButton(f"{{{placeholder}}}")
            btn.setObjectName("PlaceholderChip")
            btn.setToolTip(tip)
            btn.clicked.connect(lambda _, p=placeholder: self._insert_placeholder(p))
            chips.addWidget(btn)
        chips.addStretch(1)
        layout.addLayout(chips)

        # Секция гендерных вариантов. Показывается, только если в тексте
        # присутствует {GenderVarN}. Каждый плейсхолдер — свой виджет с
        # двумя полями. Значения сохраняются в шаблон, при вставке
        # подставляются автоматически по полу персонажа.
        self._gender_section = QWidget()
        section_layout = QVBoxLayout(self._gender_section)
        section_layout.setContentsMargins(0, 6, 0, 0)
        section_layout.setSpacing(6)

        gender_title = QLabel("Гендерные варианты (задаются один раз):")
        gender_title.setObjectName("SectionTitle")
        section_layout.addWidget(gender_title)

        self._gender_scroll = QScrollArea()
        self._gender_scroll.setWidgetResizable(True)
        self._gender_scroll.setMaximumHeight(220)
        gender_content = QWidget()
        self._gender_layout = QVBoxLayout(gender_content)
        self._gender_layout.setContentsMargins(0, 0, 0, 0)
        self._gender_layout.setSpacing(8)
        self._gender_layout.addStretch(1)  # маркер конца
        self._gender_scroll.setWidget(gender_content)
        section_layout.addWidget(self._gender_scroll)

        layout.addWidget(self._gender_section)
        self._gender_section.setVisible(False)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch(1)
        save_btn = QPushButton("Сохранить")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self.cancel_requested.emit)
        actions.addWidget(save_btn)
        actions.addWidget(cancel_btn)
        layout.addLayout(actions)

    # ---------------------------------------------------------- горячие клавиши

    def _install_shortcuts(self) -> None:
        esc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        esc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        esc.activated.connect(self.cancel_requested.emit)
        self._name.returnPressed.connect(self._save)

    # ---------------------------------------------------------- гендерные виджеты

    def _on_text_changed(self) -> None:
        """Синхронизирует виджеты с плейсхолдерами в тексте.

        Виджеты для удалённых плейсхолдеров прячутся, а не уничтожаются:
        если пользователь случайно стёр ``{GenderVar1}`` и вернул его —
        варианты останутся на месте.
        """
        present = set(extract_gender_var_placeholders(self._text.toPlainText()))

        for name, widget in self._gender_vars.items():
            widget.setVisible(name in present)

        for name in present - self._gender_vars.keys():
            self._create_gender_var(name, {})

        self._gender_section.setVisible(bool(present))

    def _create_gender_var(self, name: str, variants: dict) -> None:
        widget = GenderVarEditorWidget(
            name,
            male=str(variants.get("male", "") or ""),
            female=str(variants.get("female", "") or ""),
        )
        # Перед stretch'ем.
        self._gender_layout.insertWidget(self._gender_layout.count() - 1, widget)
        self._gender_vars[name] = widget

    def _clear_gender_vars(self) -> None:
        # Явный takeAt, а не deleteLater — иначе count() на следующем
        # шаге вернёт старые виджеты, ещё не удалённые event loop'ом.
        while self._gender_layout.count() > 1:
            item = self._gender_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._gender_vars.clear()

    # ---------------------------------------------------------- действия

    def _insert_placeholder(self, placeholder: str) -> None:
        self._text.insertPlainText("{" + placeholder + "}")
        self._text.setFocus()

    def _save(self) -> None:
        name, text, gender_vars = self.get_data()
        if not name:
            QMessageBox.warning(self, "Ошибка", "Название не может быть пустым.")
            self._name.setFocus()
            return
        self.save_requested.emit(name, text, gender_vars)
