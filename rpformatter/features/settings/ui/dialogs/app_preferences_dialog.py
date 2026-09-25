from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from rpformatter.features.settings.ui.preferences import (
    AppearanceTab,
    DeepSeekTab,
    EditorTab,
    ShortcutsTab,
    SoundTab,
    TypographyTab,
)

from rpformatter.app.theme import APP_PREFERENCES_DIALOG_QSS, apply_panel_ui_fonts
from rpformatter.core.stores.app_preferences_store import AppPreferences, AppPreferencesStore
from rpformatter.features.settings.ui.settings_manager.manager_widget import SettingsManagerWidget


class AppPreferencesDialog(QDialog):
    """Единая панель настроек приложения."""

    preferences_saved = Signal(object)
    settings_saved = Signal()
    setting_activated = Signal(str)

    def __init__(
            self,
            store: AppPreferencesStore,
            initial_prompt_key: str,
            parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("AppPreferencesDialog")
        self.setWindowTitle("Настройки")
        self.setMinimumSize(1200, 720)
        self.setStyleSheet(APP_PREFERENCES_DIALOG_QSS)

        self._initial_prompt_key = initial_prompt_key
        self._store = store
        self._working = deepcopy(store.preferences)
        self._prefs_dirty = False

        self._tabs: list[tuple[QWidget, object]] = []  # (widget, has_collect_into)
        self._build_ui()
        apply_panel_ui_fonts(self)
        self._load_form_from_prefs()
        self._resize_to_screen()

    # ---------------------------------------------------------- UI

    def _resize_to_screen(self) -> None:
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            self.resize(1200, 720)
            return
        geo = screen.availableGeometry()
        self.resize(geo.width(), geo.height())

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        title = QLabel("Настройки")
        title.setObjectName("DialogTitle")
        root.addWidget(title)

        self._tabs_widget = QTabWidget()
        self._tabs_widget.setDocumentMode(False)
        root.addWidget(self._tabs_widget, stretch=1)

        self._add_prefs_tab("Внешний вид", AppearanceTab())
        self._add_prefs_tab("Звук", SoundTab())
        self._add_prefs_tab("Редактор", EditorTab())
        self._add_prefs_tab("Типографика", TypographyTab())
        self._add_prefs_tab("DeepSeek", DeepSeekTab())
        self._add_prefs_tab("Горячие клавиши", ShortcutsTab())

        self._settings_widget = SettingsManagerWidget(
            embedded=True, initial_prompt_key=self._initial_prompt_key
        )
        self._settings_widget.saved.connect(self.settings_saved.emit)
        self._settings_widget.current_setting_changed.connect(self.setting_activated.emit)
        self._tabs_widget.addTab(self._settings_widget, "Сеттинги")

        root.addLayout(self._build_footer())

    def _add_prefs_tab(self, title: str, tab: QWidget) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(tab)
        self._tabs_widget.addTab(scroll, title)

        if hasattr(tab, "load_from"):
            self._tabs.append((tab, True))
        if hasattr(tab, "changed"):
            tab.changed.connect(self._mark_prefs_dirty)

    def _build_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        footer.addStretch(1)

        reset_btn = QPushButton("Сбросить настройки приложения")
        reset_btn.setObjectName("SecondaryButton")
        reset_btn.clicked.connect(self._on_reset)
        footer.addWidget(reset_btn)

        cancel_btn = QPushButton("Отмена")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self._on_cancel)
        footer.addWidget(cancel_btn)

        save_btn = QPushButton("Сохранить")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_save)
        footer.addWidget(save_btn)
        return footer

    # ---------------------------------------------------------- данные

    def _load_form_from_prefs(self) -> None:
        for widget, _ in self._tabs:
            widget.load_from(self._working)  # type: ignore[attr-defined]
        self._prefs_dirty = False

    def _collect_prefs_from_form(self) -> AppPreferences:
        data: dict = {}
        for widget, _ in self._tabs:
            widget.collect_into(data)  # type: ignore[attr-defined]
        return AppPreferences(**data).clamp()

    # ---------------------------------------------------------- dirty

    def _mark_prefs_dirty(self) -> None:
        self._prefs_dirty = True

    # ---------------------------------------------------------- действия

    def _on_reset(self) -> None:
        reply = QMessageBox.question(
            self,
            "Сброс настроек",
            "Вернуть настройки приложения (не RP-сеттинги) к значениям по умолчанию?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._working = AppPreferences()
        self._load_form_from_prefs()
        self._prefs_dirty = True

    def _on_save(self) -> None:
        if self._settings_widget.is_dirty():
            if not self._settings_widget.try_save():
                return

        prefs = self._collect_prefs_from_form()
        self._store.save(prefs)
        self._working = deepcopy(prefs)
        self._prefs_dirty = False
        self.preferences_saved.emit(prefs)
        self.accept()

    def _on_cancel(self) -> None:
        if self._confirm_close_if_dirty():
            self.reject()

    def _confirm_close_if_dirty(self) -> bool:
        if not (self._settings_widget.is_dirty() or self._prefs_dirty):
            return True
        reply = QMessageBox.question(
            self,
            "Несохранённые изменения",
            "Закрыть без сохранения?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return reply == QMessageBox.StandardButton.Yes

    def closeEvent(self, event) -> None:
        if not self._confirm_close_if_dirty():
            event.ignore()
            return
        super().closeEvent(event)
