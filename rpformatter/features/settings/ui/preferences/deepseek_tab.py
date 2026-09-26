"""Вкладка настроек встроенного WebView DeepSeek.

Две настройки, обе влияют на отображение страницы DeepSeek:

- **Масштаб** — общий зум страницы через
  :meth:`~PySide6.QtWebEngineWidgets.QWebEngineView.setZoomFactor`.
- **Размер шрифта в чате** — CSS-переменная ``--custom-font-size``,
  которую страница DeepSeek читает для стилей сообщений.

Настройки применяются при сохранении через
:meth:`~rpformatter.features.deepseek.ui.webview.DeepSeekWebContainer.apply_preferences`.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout, QLabel, QSpinBox, QVBoxLayout

from rpformatter.core.stores.app_preferences_store import AppPreferences
from .base import PreferencesTab


class DeepSeekTab(PreferencesTab):
    """Масштаб страницы и шрифт встроенного WebView.

    Диапазоны значений выбраны так, чтобы покрывать практические
    сценарии: от 0.5× (для больших мониторов) до 3.0× (для
    слабовидящих), шрифт от 10 до 32 px. Границы совпадают с
    :meth:`AppPreferences.clamp` — пользователь не увидит обрезания.
    """

    changed = Signal()
    """Эмитится при изменении любого поля."""

    def __init__(self, parent=None):
        """Создаёт форму настроек DeepSeek.

        Args:
            parent: Родительский виджет.
        """
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("Встроенный чат DeepSeek")
        title.setObjectName("SectionTitle")
        hint = QLabel("Масштаб страницы и размер шрифта сообщений в WebView.")
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)

        self.zoom_spin = QDoubleSpinBox()
        self.zoom_spin.setRange(0.5, 3.0)
        self.zoom_spin.setSingleStep(0.05)
        self.zoom_spin.setDecimals(2)
        self.zoom_spin.valueChanged.connect(self._emit_changed)
        form.addRow("Масштаб страницы:", self.zoom_spin)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(10, 32)
        self.font_spin.setSuffix(" px")
        self.font_spin.valueChanged.connect(self._emit_changed)
        form.addRow("Размер шрифта в чате:", self.font_spin)

        layout.addLayout(form)
        layout.addStretch(1)

    def _emit_changed(self, *_):
        """Эмитит :attr:`changed` и игнорирует аргументы от сигналов."""
        self.changed.emit()

    def load_from(self, prefs: AppPreferences) -> None:
        """Заполняет поля из снимка настроек.

        Args:
            prefs: Снимок настроек.
        """
        self.zoom_spin.setValue(prefs.deepseek_zoom)
        self.font_spin.setValue(prefs.deepseek_font_size_px)

    def collect_into(self, data: dict) -> None:
        """Записывает текущее состояние полей в общий словарь.

        Args:
            data: Словарь для записи.
        """
        data["deepseek_zoom"] = self.zoom_spin.value()
        data["deepseek_font_size_px"] = self.font_spin.value()
