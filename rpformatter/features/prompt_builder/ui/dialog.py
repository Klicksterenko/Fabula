"""Модальный диалог Prompt Builder для создания RP-промптов.

Диалог состоит из двух панелей в :class:`~PySide6.QtWidgets.QSplitter`:

- **Слева** — форма: название мира, описание мира, имя персонажа,
  описание персонажа, заметки игрока, список правил с чекбоксами,
  выбор режима мышления DeepSeek V4.
- **Справа** — живой предпросмотр: текст обновляется при каждом
  изменении любого поля или чекбокса.

Кнопка «Создать» эмитит :attr:`PromptBuilderDialog.prompt_created`
с готовым текстом. Родительский код (главное окно) передаёт этот
текст в
:class:`~rpformatter.features.editor.ui.output_editor.OutputEditor`
или копирует в буфер обмена.

Диалог не сохраняет состояние на диск: он создаётся заново при
каждом открытии. Если нужно сохранять черновики — это делается
на уровне вызывающего кода через
:class:`~rpformatter.core.stores.app_preferences_store.AppPreferences`
или отдельный стор.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme.qss import PROMPT_BUILDER_DIALOG_QSS
from rpformatter.features.prompt_builder.domain.builder import (
    CharacterInfo,
    PromptBuilder,
    PromptConfig,
    ThinkingMode,
    WorldInfo,
)


class PromptBuilderDialog(QDialog):
    """Модальный диалог сборки системного промпта.

    Сигналы:
        prompt_created: Эмитится при нажатии «Создать». Аргумент —
            готовый текст промпта. После эмита диалог закрывается
            с кодом ``Accepted``.

    Пример использования::

        dialog = PromptBuilderDialog(parent=main_window)
        dialog.prompt_created.connect(
            lambda text: output_editor.insert_text_into_active_tab(text)
        )
        dialog.exec()
    """

    prompt_created = Signal(str)
    """Готовый текст промпта для вставки в редактор."""

    def __init__(
            self,
            parent: Optional[QWidget] = None,
            *,
            builder: Optional[PromptBuilder] = None,
            initial_config: Optional[PromptConfig] = None,
    ) -> None:
        """Создаёт диалог и строит UI.

        Args:
            parent: Родительский виджет.
            builder: Экземпляр :class:`PromptBuilder`. Если ``None``,
                создаётся с :attr:`PromptBuilder.DEFAULT_RULES`.
            initial_config: Начальная конфигурация. Если ``None``,
                используется пустая конфигурация с активными
                правилами по умолчанию.
        """
        super().__init__(parent)
        self.setWindowTitle("Создание промпта")
        self.setMinimumSize(1080, 720)
        screen = self.screen() or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        self.resize(max(1080, int(geo.width() * 0.5)), max(720, int(geo.height() * 0.75)))
        self.setModal(True)

        self.setStyleSheet(PROMPT_BUILDER_DIALOG_QSS)

        self._builder = builder or PromptBuilder()
        self._config = initial_config or self._make_default_config()
        self._rule_checkboxes: dict[str, QCheckBox] = {}

        self._build_ui()
        self._load_config_into_ui()
        self._refresh_preview()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        """Собирает splitter: форма слева, предпросмотр справа."""
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 12)
        root.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        splitter.addWidget(self._build_form_panel())
        splitter.addWidget(self._build_preview_panel())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 4)
        splitter.setSizes([420, 560])

        root.addWidget(splitter, stretch=1)

        buttons = QDialogButtonBox()
        create_btn = buttons.addButton(
            "Создать", QDialogButtonBox.ButtonRole.AcceptRole
        )
        create_btn.setObjectName("PrimaryButton")
        cancel_btn = buttons.addButton(
            "Отмена", QDialogButtonBox.ButtonRole.RejectRole
        )
        cancel_btn.setObjectName("SecondaryButton")
        buttons.accepted.connect(self._on_create)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_form_panel(self) -> QWidget:
        """Левая панель: скроллируемая форма."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)

        # --- Мир ---
        world_group = QGroupBox("Мир")
        world_form = QFormLayout(world_group)
        world_form.setSpacing(6)

        self.world_name_edit = QLineEdit()
        self.world_name_edit.setPlaceholderText("Например, «Гарри Поттер (AU, 1980)»")
        self.world_name_edit.textChanged.connect(self._refresh_preview)
        world_form.addRow("Название мира:", self.world_name_edit)

        self.world_desc_edit = QPlainTextEdit()
        self.world_desc_edit.setPlaceholderText(
            "Эпоха, ключевые события, правила магии/технологий, социальный уклад..."
        )
        self.world_desc_edit.setMaximumHeight(100)
        self.world_desc_edit.textChanged.connect(self._refresh_preview)
        world_form.addRow("Описание мира:", self.world_desc_edit)

        layout.addWidget(world_group)

        # --- Персонаж ---
        char_group = QGroupBox("Персонаж игрока")
        char_form = QFormLayout(char_group)
        char_form.setSpacing(6)

        self.char_name_edit = QLineEdit()
        self.char_name_edit.setPlaceholderText("Имя персонажа")
        self.char_name_edit.textChanged.connect(self._refresh_preview)
        char_form.addRow("Имя:", self.char_name_edit)

        self.char_desc_edit = QPlainTextEdit()
        self.char_desc_edit.setPlaceholderText(
            "Лор, внешность, характер, биография, мотивация, навыки..."
        )
        self.char_desc_edit.setMaximumHeight(120)
        self.char_desc_edit.textChanged.connect(self._refresh_preview)
        char_form.addRow("Описание:", self.char_desc_edit)

        layout.addWidget(char_group)

        # --- Заметки игрока ---
        notes_group = QGroupBox("Заметки игрока")
        notes_layout = QVBoxLayout(notes_group)
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText(
            "Произвольные заметки: предпочтения по темпу, темы, которых "
            "хотите избежать, дополнительные инструкции..."
        )
        self.notes_edit.setMaximumHeight(80)
        self.notes_edit.textChanged.connect(self._refresh_preview)
        notes_layout.addWidget(self.notes_edit)
        layout.addWidget(notes_group)

        # --- Режим мышления ---
        thinking_group = QGroupBox("Режим мышления DeepSeek V4")
        thinking_layout = QVBoxLayout(thinking_group)
        self.thinking_combo = QComboBox()
        self.thinking_combo.addItem(
            "По умолчанию (модель решает сама)", ThinkingMode.DEFAULT
        )
        self.thinking_combo.addItem(
            "Погружение в персонажа (〖角色沉浸要求〗)", ThinkingMode.IMMERSION
        )
        self.thinking_combo.addItem(
            "Чистый анализ (〖思维模式要求〗)", ThinkingMode.PURE_ANALYSIS
        )
        self.thinking_combo.currentIndexChanged.connect(self._refresh_preview)
        thinking_layout.addWidget(self.thinking_combo)
        layout.addWidget(thinking_group)

        # --- Правила ---
        rules_group = QGroupBox("Правила")
        rules_layout = QVBoxLayout(rules_group)
        rules_layout.setSpacing(4)

        for rule in self._builder.rules:
            cb = QCheckBox(rule.title)
            cb.setChecked(rule.rule_id in self._config.active_rules)
            cb.toggled.connect(self._refresh_preview)
            self._rule_checkboxes[rule.rule_id] = cb
            rules_layout.addWidget(cb)

        layout.addWidget(rules_group)
        layout.addStretch(1)

        scroll.setWidget(container)
        return scroll

    def _build_preview_panel(self) -> QWidget:
        """Правая панель: предпросмотр с кнопкой копирования."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 0, 0, 0)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.addWidget(QLabel("Предпросмотр"))
        header.addStretch(1)
        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setPlaceholderText("Заполните поля слева...")
        layout.addLayout(header)
        layout.addWidget(self.preview_edit, stretch=1)

        return panel

    # ------------------------------------------------------------------ данные

    @staticmethod
    def _make_default_config() -> PromptConfig:
        """Создаёт конфигурацию с активными правилами по умолчанию."""
        default_active = [
            rule.rule_id for rule in PromptBuilder.DEFAULT_RULES if rule.default_enabled
        ]
        return PromptConfig(active_rules=default_active)

    def _load_config_into_ui(self) -> None:
        """Заполняет поля формы значениями из :attr:`_config`."""
        self.world_name_edit.setText(self._config.world.name)
        self.world_desc_edit.setPlainText(self._config.world.description)
        self.char_name_edit.setText(self._config.character.name)
        self.char_desc_edit.setPlainText(self._config.character.description)
        self.notes_edit.setPlainText(self._config.player_notes)

        index = self.thinking_combo.findData(self._config.thinking_mode)
        if index >= 0:
            self.thinking_combo.setCurrentIndex(index)

    def _collect_config(self) -> PromptConfig:
        """Собирает актуальную конфигурацию из полей формы."""
        active_rules = [
            rule_id
            for rule_id, cb in self._rule_checkboxes.items()
            if cb.isChecked()
        ]
        return PromptConfig(
            role=self._config.role,  # роль не редактируется в UI
            world=WorldInfo(
                name=self.world_name_edit.text().strip(),
                description=self.world_desc_edit.toPlainText().strip(),
            ),
            character=CharacterInfo(
                name=self.char_name_edit.text().strip(),
                description=self.char_desc_edit.toPlainText().strip(),
            ),
            player_notes=self.notes_edit.toPlainText().strip(),
            active_rules=active_rules,
            output_format=self._config.output_format,
            thinking_mode=self.thinking_combo.currentData(),
        )

    # ------------------------------------------------------------------ события

    def _refresh_preview(self) -> None:
        """Пересобирает предпросмотр из текущего состояния формы."""
        config = self._collect_config()
        self._config = config
        text = self._builder.build(config)
        self.preview_edit.setPlainText(text)

    def _on_create(self) -> None:
        """Эмитит готовый промпт и закрывает диалог."""
        config = self._collect_config()
        text = self._builder.build(config)
        if not text:
            return
        QApplication.clipboard().setText(text)
        self.prompt_created.emit(text)
        self.accept()
