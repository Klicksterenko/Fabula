"""Вкладка настроек поведения редактора.

Две группы настроек:

- **Автоформат при вводе** — схлопывание тройных переводов строк
  в двойные. Работает по таймеру в
  :class:`~rpformatter.features.editor.ui.widgets.output_editor.OutputEditor`.
- **Значения по умолчанию для чекбоксов** — например, должен ли
  чекбокс «Предупреждение» быть отмечен при старте.

Вторая группа не влияет на текущий сеанс: значения применяются
при следующем открытии приложения или после сохранения настроек
с флагом ``update_toolbar_defaults``.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QGroupBox, QLabel, QVBoxLayout

from rpformatter.core.stores.app_preferences_store import AppPreferences
from .base import PreferencesTab


class EditorTab(PreferencesTab):
    """Поведение сборки и значения по умолчанию для редактора.

    Не содержит настроек типографики — для них отдельная вкладка
    :class:`~rpformatter.features.settings.ui.preferences.typography_tab.TypographyTab`.
    Здесь только то, что влияет на *когда* и *как* применяются
    правила, а не на *какие* правила применять.
    """

    changed = Signal()
    """Эмитится при любом изменении любого поля вкладки."""

    def __init__(self, parent=None):
        """Создаёт форму настроек редактора.

        Args:
            parent: Родительский виджет.
        """
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("Сборка текста")
        title.setObjectName("SectionTitle")
        hint = QLabel("Поведение кнопок «Собрать» и панели инструментов редактора.")
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        self.auto_normalize_cb = QCheckBox("Автоматически нормализовать лишние пустые строки")
        self.auto_normalize_cb.toggled.connect(self._emit_changed)
        layout.addWidget(self.auto_normalize_cb)

        defaults_box = QGroupBox("Значения по умолчанию для чекбоксов")
        defaults_layout = QVBoxLayout(defaults_box)
        self.default_warning_cb = QCheckBox("«Предупреждение» включено")
        self.default_warning_cb.toggled.connect(self._emit_changed)
        defaults_layout.addWidget(self.default_warning_cb)
        layout.addWidget(defaults_box)
        layout.addStretch(1)

    def _emit_changed(self, *_):
        """Эмитит :attr:`changed` и игнорирует аргументы от сигналов."""
        self.changed.emit()

    def load_from(self, prefs: AppPreferences) -> None:
        """Заполняет поля из снимка настроек.

        Args:
            prefs: Снимок настроек.
        """
        self.auto_normalize_cb.setChecked(prefs.auto_normalize_paragraphs)
        self.default_warning_cb.setChecked(prefs.default_warning_checked)

    def collect_into(self, data: dict) -> None:
        """Записывает текущее состояние полей в общий словарь.

        Args:
            data: Словарь для записи.
        """
        data["auto_normalize_paragraphs"] = self.auto_normalize_cb.isChecked()
        data["default_warning_checked"] = self.default_warning_cb.isChecked()
