from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget, QApplication,
)

from rpformatter.core.models.app_preferences_store import AppPreferences, AppPreferencesStore
from rpformatter.core.typography import TYPOGRAPHY_RULE_LABELS, TypographyOptions
from rpformatter.gui.dialogs.settings_manager_dialog import SettingsManagerWidget
from rpformatter.gui.theme import APP_PREFERENCES_DIALOG_QSS, apply_panel_ui_fonts
from rpformatter.gui.widgets.output_editor.shortcuts import SHORTCUT_REGISTRY


class AppPreferencesDialog(QDialog):
    """Единая панель настроек приложения с вкладками."""

    preferences_saved = Signal(object)
    settings_saved = Signal()
    setting_activated = Signal(str)

    def __init__(
        self,
        store: AppPreferencesStore,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("AppPreferencesDialog")
        self.setWindowTitle("Настройки")
        self.setMinimumSize(1200, 720)
        self.setStyleSheet(APP_PREFERENCES_DIALOG_QSS)

        # Размер окна: 50% ширины x 30% высоты экрана,
        # но не меньше минимального размера.
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            w = max(self.minimumWidth(), int(geo.width() * 0.6))
            h = max(self.minimumHeight(), int(geo.height() * 0.8))
            self.resize(w, h)
        else:
            self.resize(1200, 720)

        self._store = store
        self._working = deepcopy(store.preferences)
        self._prefs_dirty = False

        self._build_ui()
        apply_panel_ui_fonts(self)
        self._load_form_from_prefs()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        header = QVBoxLayout()
        header.setSpacing(4)
        title = QLabel("Настройки")
        title.setObjectName("DialogTitle")
        subtitle = QLabel("Внешний вид, звук, редактор, DeepSeek и RP-сеттинги")
        subtitle.setObjectName("DialogSubtitle")
        header.addWidget(title)
        header.addWidget(subtitle)
        root.addLayout(header)

        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(False)
        root.addWidget(self._tabs, stretch=1)

        self._appearance_tab = self._make_scroll_tab(self._build_appearance_tab())
        self._tabs.addTab(self._appearance_tab, "Внешний вид")

        self._sound_tab = self._make_scroll_tab(self._build_sound_tab())
        self._tabs.addTab(self._sound_tab, "Звук")

        self._editor_tab = self._make_scroll_tab(self._build_editor_tab())
        self._tabs.addTab(self._editor_tab, "Редактор")

        self._typography_tab = self._make_scroll_tab(self._build_typography_tab())
        self._tabs.addTab(self._typography_tab, "Типографика")

        self._deepseek_tab = self._make_scroll_tab(self._build_deepseek_tab())
        self._tabs.addTab(self._deepseek_tab, "DeepSeek")

        self._shortcuts_tab = self._make_scroll_tab(self._build_shortcuts_tab())
        self._tabs.addTab(self._shortcuts_tab, "Горячие клавиши")

        self._settings_widget = SettingsManagerWidget(embedded=True)
        self._settings_widget.saved.connect(self.settings_saved.emit)
        self._settings_widget.current_setting_changed.connect(self.setting_activated.emit)
        self._tabs.addTab(self._settings_widget, "Сеттинги")

        footer = QHBoxLayout()
        footer.addStretch(1)
        reset_btn = QPushButton("Сбросить настройки приложения")
        reset_btn.setObjectName("SecondaryButton")
        reset_btn.clicked.connect(self._on_reset)
        footer.addWidget(reset_btn)

        cancel_btn = QPushButton("Отмена")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self._on_cancel)
        save_btn = QPushButton("Сохранить")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_save)
        footer.addWidget(cancel_btn)
        footer.addWidget(save_btn)
        root.addLayout(footer)

    @staticmethod
    def _make_scroll_tab(content: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        return scroll

    @staticmethod
    def _section(title: str, hint: str = "") -> tuple[QLabel, QLabel | None]:
        title_label = QLabel(title)
        title_label.setObjectName("SectionTitle")
        if not hint:
            return title_label, None
        hint_label = QLabel(hint)
        hint_label.setObjectName("FieldHint")
        hint_label.setWordWrap(True)
        return title_label, hint_label

    def _build_appearance_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("PrefsTabContent")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title, hint = self._section(
            "Шрифт интерфейса",
            "Семейство и размеры текста в панелях, диалогах и редакторе.",
        )
        layout.addWidget(title)
        if hint:
            layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.font_family_combo = QComboBox()
        self.font_family_combo.addItems(AppPreferencesStore.FONT_FAMILIES)
        self.font_family_combo.currentTextChanged.connect(self._mark_prefs_dirty)
        form.addRow("Семейство:", self.font_family_combo)

        self.font_body_spin = QSpinBox()
        self.font_body_spin.setRange(8, 32)
        self.font_body_spin.valueChanged.connect(self._mark_prefs_dirty)
        form.addRow("Основной текст:", self.font_body_spin)

        self.font_small_spin = QSpinBox()
        self.font_small_spin.setRange(8, 32)
        self.font_small_spin.valueChanged.connect(self._mark_prefs_dirty)
        form.addRow("Подписи и подсказки:", self.font_small_spin)

        self.font_heading_spin = QSpinBox()
        self.font_heading_spin.setRange(8, 32)
        self.font_heading_spin.valueChanged.connect(self._mark_prefs_dirty)
        form.addRow("Заголовки секций:", self.font_heading_spin)

        self.font_title_spin = QSpinBox()
        self.font_title_spin.setRange(8, 32)
        self.font_title_spin.valueChanged.connect(self._mark_prefs_dirty)
        form.addRow("Заголовки окон:", self.font_title_spin)

        self.font_editor_spin = QSpinBox()
        self.font_editor_spin.setRange(10, 48)
        self.font_editor_spin.valueChanged.connect(self._mark_prefs_dirty)
        form.addRow("Текст редактора:", self.font_editor_spin)

        layout.addLayout(form)
        layout.addStretch(1)
        return tab

    def _build_sound_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("PrefsTabContent")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title, hint = self._section(
            "Звук нажатия клавиш",
            "Короткий звук при вводе текста в редакторе RP.",
        )
        layout.addWidget(title)
        if hint:
            layout.addWidget(hint)

        self.sound_enabled_cb = QCheckBox("Включить звук печати")
        self.sound_enabled_cb.toggled.connect(self._mark_prefs_dirty)
        layout.addWidget(self.sound_enabled_cb)

        volume_row = QHBoxLayout()
        volume_row.addWidget(QLabel("Громкость:"))
        self.sound_volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.sound_volume_slider.setRange(0, 100)
        self.sound_volume_slider.valueChanged.connect(self._on_volume_slider)
        volume_row.addWidget(self.sound_volume_slider, stretch=1)
        self.sound_volume_label = QLabel("50%")
        self.sound_volume_label.setObjectName("FieldHint")
        volume_row.addWidget(self.sound_volume_label)
        layout.addLayout(volume_row)

        file_row = QHBoxLayout()
        self.sound_path_edit = QLineEdit()
        self.sound_path_edit.setReadOnly(True)
        self.sound_path_edit.setPlaceholderText("Путь к .wav файлу")
        browse_btn = QPushButton("Обзор…")
        browse_btn.clicked.connect(self._browse_sound_file)
        file_row.addWidget(self.sound_path_edit, stretch=1)
        file_row.addWidget(browse_btn)
        layout.addLayout(file_row)

        path_hint = QLabel("По умолчанию: public/sounds/key_pressed.wav")
        path_hint.setObjectName("FieldHint")
        layout.addWidget(path_hint)
        layout.addStretch(1)
        return tab

    def _build_editor_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("PrefsTabContent")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title, hint = self._section(
            "Сборка текста",
            "Поведение кнопок «Собрать» и панели инструментов редактора.",
        )
        layout.addWidget(title)
        if hint:
            layout.addWidget(hint)

        self.auto_normalize_cb = QCheckBox("Автоматически нормализовать лишние пустые строки")
        self.auto_normalize_cb.toggled.connect(self._mark_prefs_dirty)
        layout.addWidget(self.auto_normalize_cb)

        defaults_box = QGroupBox("Значения по умолчанию для чекбоксов")
        defaults_layout = QVBoxLayout(defaults_box)
        self.default_warning_cb = QCheckBox("«Предупреждение» включено")
        self.default_warning_cb.toggled.connect(self._mark_prefs_dirty)
        defaults_layout.addWidget(self.default_warning_cb)
        layout.addWidget(defaults_box)
        layout.addStretch(1)
        return tab

    def _build_typography_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("PrefsTabContent")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title, hint = self._section(
            "Правила типографики",
            "Каждое правило применяется при сборке текста (Ctrl+Enter), если включена типографика.",
        )
        layout.addWidget(title)
        if hint:
            layout.addWidget(hint)

        self.typography_cb = QCheckBox("Применять типографику при сборке")
        self.typography_cb.toggled.connect(self._mark_prefs_dirty)
        layout.addWidget(self.typography_cb)

        tools = QHBoxLayout()
        enable_all_btn = QPushButton("Включить все правила")
        enable_all_btn.clicked.connect(lambda: self._set_all_typography_rules(True))
        disable_all_btn = QPushButton("Выключить все правила")
        disable_all_btn.clicked.connect(lambda: self._set_all_typography_rules(False))
        tools.addWidget(enable_all_btn)
        tools.addWidget(disable_all_btn)
        tools.addStretch(1)
        layout.addLayout(tools)

        self._typography_checkboxes: dict[str, QCheckBox] = {}

        groups: dict[str, list[str]] = {
            "Базовая очистка": [
                "normalize_line_endings",
                "trim_trailing_spaces",
                "collapse_spaces",
                "trim_spaces_before_newline",
                "collapse_blank_lines",
            ],
            "Знаки препинания": [
                "remove_space_before_punctuation",
                "add_space_after_punctuation",
                "ellipsis_from_dots",
                "collapse_ellipsis",
                "merge_dot_ellipsis",
                "ellipsis_spacing",
            ],
            "Тире и кавычки": [
                "dash_paragraph_start",
                "hyphen_to_em_dash",
                "nested_quotes",
                "guillemet_spacing",
            ],
            "Скобки и оформление": [
                "space_before_parenthesis",
                "trim_inside_parentheses",
                "trim_before_closing_parenthesis",
                "space_after_closing_parenthesis",
                "exclamation_before_dash",
                "asterisk_spacing",
            ],
        }

        for group_title, rule_keys in groups.items():
            box = QGroupBox(group_title)
            box_layout = QVBoxLayout(box)
            for key in rule_keys:
                cb = QCheckBox(TYPOGRAPHY_RULE_LABELS[key])
                cb.toggled.connect(self._mark_prefs_dirty)
                box_layout.addWidget(cb)
                self._typography_checkboxes[key] = cb
            layout.addWidget(box)

        layout.addStretch(1)
        return tab

    def _set_all_typography_rules(self, enabled: bool) -> None:
        for cb in self._typography_checkboxes.values():
            cb.setChecked(enabled)
        self._mark_prefs_dirty()

    def _build_deepseek_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("PrefsTabContent")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title, hint = self._section(
            "Встроенный чат DeepSeek",
            "Масштаб страницы и размер шрифта сообщений в WebView.",
        )
        layout.addWidget(title)
        if hint:
            layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)

        self.deepseek_zoom_spin = QDoubleSpinBox()
        self.deepseek_zoom_spin.setRange(0.5, 3.0)
        self.deepseek_zoom_spin.setSingleStep(0.05)
        self.deepseek_zoom_spin.setDecimals(2)
        self.deepseek_zoom_spin.valueChanged.connect(self._mark_prefs_dirty)
        form.addRow("Масштаб страницы:", self.deepseek_zoom_spin)

        self.deepseek_font_spin = QSpinBox()
        self.deepseek_font_spin.setRange(10, 32)
        self.deepseek_font_spin.setSuffix(" px")
        self.deepseek_font_spin.valueChanged.connect(self._mark_prefs_dirty)
        form.addRow("Размер шрифта в чате:", self.deepseek_font_spin)

        layout.addLayout(form)
        layout.addStretch(1)
        return tab

    def _build_shortcuts_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("PrefsTabContent")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title, hint = self._section(
            "Горячие клавиши",
            "Справочник сочетаний клавиш. Изменение комбинаций пока недоступно.",
        )
        layout.addWidget(title)
        if hint:
            layout.addWidget(hint)

        self.shortcuts_table = QTableWidget(0, 3)
        self.shortcuts_table.setHorizontalHeaderLabels(["Действие", "Клавиши", "Группа"])
        self.shortcuts_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.shortcuts_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.shortcuts_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.shortcuts_table.verticalHeader().setVisible(False)
        self.shortcuts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.shortcuts_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.shortcuts_table.setAlternatingRowColors(True)

        group_labels = {
            "editor": "Редактор",
            "translator": "Переводчик",
            "characters": "Персонажи",
            "window": "Окно",
        }

        rows = sorted(
            SHORTCUT_REGISTRY.items(),
            key=lambda item: (item[1].group, item[1].description or item[0]),
        )
        self.shortcuts_table.setRowCount(len(rows))
        for row, (action_id, spec) in enumerate(rows):
            desc = spec.description or action_id.replace("_", " ").capitalize()
            keys = " / ".join(spec.sequences)
            group = group_labels.get(spec.group, spec.group)
            self.shortcuts_table.setItem(row, 0, QTableWidgetItem(desc))
            self.shortcuts_table.setItem(row, 1, QTableWidgetItem(keys))
            self.shortcuts_table.setItem(row, 2, QTableWidgetItem(group))

        layout.addWidget(self.shortcuts_table)
        return tab

    def _load_form_from_prefs(self) -> None:
        p = self._working
        self.font_family_combo.setCurrentText(p.ui_font_family)
        self.font_body_spin.setValue(p.font_pt_body)
        self.font_small_spin.setValue(p.font_pt_small)
        self.font_heading_spin.setValue(p.font_pt_heading)
        self.font_title_spin.setValue(p.font_pt_title)
        self.font_editor_spin.setValue(p.font_pt_editor)

        self.sound_enabled_cb.setChecked(p.typing_sound_enabled)
        self.sound_volume_slider.setValue(int(round(p.typing_sound_volume * 100)))
        self.sound_path_edit.setText(p.typing_sound_path)

        self.typography_cb.setChecked(p.typography_on_build)
        for key, cb in self._typography_checkboxes.items():
            cb.setChecked(getattr(p.typography, key))

        self.auto_normalize_cb.setChecked(p.auto_normalize_paragraphs)
        self.default_warning_cb.setChecked(p.default_warning_checked)

        self.deepseek_zoom_spin.setValue(p.deepseek_zoom)
        self.deepseek_font_spin.setValue(p.deepseek_font_size_px)
        self._prefs_dirty = False

    def _collect_typography_options(self) -> TypographyOptions:
        return TypographyOptions(
            **{key: cb.isChecked() for key, cb in self._typography_checkboxes.items()}
        )

    def _collect_prefs_from_form(self) -> AppPreferences:
        return AppPreferences(
            ui_font_family=self.font_family_combo.currentText().strip() or "Bahnschrift",
            font_pt_body=self.font_body_spin.value(),
            font_pt_small=self.font_small_spin.value(),
            font_pt_heading=self.font_heading_spin.value(),
            font_pt_title=self.font_title_spin.value(),
            font_pt_editor=self.font_editor_spin.value(),
            typing_sound_enabled=self.sound_enabled_cb.isChecked(),
            typing_sound_volume=self.sound_volume_slider.value() / 100.0,
            typing_sound_path=self.sound_path_edit.text().strip() or "public/sounds/key_pressed.wav",
            default_warning_checked=self.default_warning_cb.isChecked(),
            auto_normalize_paragraphs=self.auto_normalize_cb.isChecked(),
            typography_on_build=self.typography_cb.isChecked(),
            typography=self._collect_typography_options(),
            deepseek_zoom=self.deepseek_zoom_spin.value(),
            deepseek_font_size_px=self.deepseek_font_spin.value(),
        ).clamp()

    def _mark_prefs_dirty(self) -> None:
        self._prefs_dirty = True

    def _on_volume_slider(self, value: int) -> None:
        self.sound_volume_label.setText(f"{value}%")
        self._mark_prefs_dirty()

    def _browse_sound_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите звук нажатия клавиш",
            self.sound_path_edit.text() or "",
            "WAV files (*.wav);;All files (*.*)",
        )
        if path:
            self.sound_path_edit.setText(path)
            self._mark_prefs_dirty()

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
        if self._settings_widget.is_dirty() or self._prefs_dirty:
            reply = QMessageBox.question(
                self,
                "Несохранённые изменения",
                "Закрыть без сохранения?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        self.reject()

    def closeEvent(self, event) -> None:
        if self._settings_widget.is_dirty() or self._prefs_dirty:
            reply = QMessageBox.question(
                self,
                "Несохранённые изменения",
                "Закрыть без сохранения?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        super().closeEvent(event)
