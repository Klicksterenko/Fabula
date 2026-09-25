from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.stores.app_preferences_store import AppPreferencesStore
from rpformatter.core.stores.build_history_store import BuildHistoryStore
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.tab_drafts_store import TabDraftsStore
from rpformatter.core.stores.settings_prompts_store import SettingsPromptsStore, SettingEntry
from rpformatter.core.world_time import parse_world_date
from rpformatter.features.deepseek.ui.webview import DeepSeekWebContainer
from rpformatter.features.editor.ui.widgets.output_editor import OutputEditor
from rpformatter.features.settings.ui.dialogs.app_preferences_dialog import AppPreferencesDialog
from rpformatter.app.theme import (
    CHAT_QSS,
    EDITOR_QSS,
    SPLITTER_QSS,
    apply_panel_ui_fonts,
    apply_preferences_to_app,
)
from rpformatter.features.characters.ui.panels.characters_panel import CharactersPanel
from rpformatter.features.editor.panels.editor_panel import EditorPanel
from rpformatter.shared.shortcuts.shortcuts import ShortcutCenter


class RPFormatterWindow(QMainWindow):
    def __init__(self, prefs_store: AppPreferencesStore | None = None):
        super().__init__()
        self.setWindowTitle("Fabula — RolePlay Formatter")
        self.setGeometry(100, 160, 1480, 700)
        self.setMinimumSize(1180, 660)
        self.showMaximized()

        self._prefs_store = prefs_store or AppPreferencesStore()

        # Данные сеттингов
        self._settings_store = SettingsPromptsStore()

        self.setting_titles: list[str] = []
        self.chat_urls: dict[str, str] = {}
        self.default_chat_url: str = ""
        self.warning_prompts: dict[str, str] = {}

        self._apply_settings_store(self._settings_store)
        self._ensure_initial_setting()

        if not self.setting_titles:
            raise RuntimeError(
                "Не удалось создать первый сеттинг и settings_prompts.json пуст. "
                f"Проверьте права на запись в {self._settings_store.path}."
            )

        app_settings = QSettings("RPFormatter", "App")

        last_setting = app_settings.value("last_setting", self.setting_titles[0])
        self.current_prompt_key = last_setting if last_setting in self.setting_titles else self.setting_titles[0]
        self.warning_prompt = self.warning_prompts[self.current_prompt_key]

        self.characters_store = CharactersStore(
            settings=app_settings,
            lore_lookup=self._lookup_lore_for_store,
        )
        self.tabs_store = TabDraftsStore(settings=app_settings, setting_id=self.current_prompt_key)
        self.tabs_store.migrate_legacy_draft(str(app_settings.value("draft_text", "") or ""))
        self.history_store = BuildHistoryStore()

        self._shortcut_center = ShortcutCenter()

        # Центральный виджет
        central = QWidget()
        central.setObjectName("rp_central")
        central.setStyleSheet(EDITOR_QSS)
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Панель персонажей
        self.characters_panel = CharactersPanel(
            self.characters_store,
            shortcut_center=self._shortcut_center,
        )
        self.characters_panel.setMaximumWidth(500)
        self.characters_panel.set_prompt_key(self.current_prompt_key)
        self.characters_panel.character_selected.connect(self._on_character_selected)
        self.characters_panel.characters_updated.connect(self._on_characters_updated)

        # Редактор
        self.output_editor = OutputEditor(
            history_store=self.history_store,
            tabs_store=self.tabs_store,
            characters_store=self.characters_store,
            shortcut_center=self._shortcut_center,
        )
        self.output_editor.set_prompt_key(self.current_prompt_key)
        self.output_editor.set_context(
            current_character=self.characters_panel.get_current_character(), warning_prompt=self.warning_prompt
        )
        self.output_editor.send_to_deepseek_requested.connect(self._send_to_deepseek)
        self.output_editor.editor_font_size_changed.connect(self._on_editor_font_size_changed)

        # Панель редактора с выбором промпта
        self.editor_panel = EditorPanel(
            output_editor=self.output_editor,
            settings_titles=self.setting_titles,
            current_prompt_key=self.current_prompt_key,
            on_prompt_changed_callback=self._on_prompt_changed,
            on_manage_settings_callback=self._open_preferences,
        )

        # DeepSeek панель
        deepseek_panel = QWidget()
        deepseek_panel.setObjectName("rp_deepseek_panel")
        deepseek_panel.setStyleSheet(CHAT_QSS)
        deepseek_panel.setMinimumWidth(800)
        deepseek_panel.setMaximumWidth(1200)
        dp_layout = QVBoxLayout(deepseek_panel)
        dp_layout.setContentsMargins(0, 0, 0, 0)
        dp_layout.setSpacing(0)

        self.deepseek = DeepSeekWebContainer(parent=deepseek_panel)
        self.deepseek.world_state_bridge.worldStateReceived.connect(self._on_world_state_received)
        dp_layout.addWidget(self.deepseek, stretch=1)

        self._shortcut_center.bind_group(
            "window",
            self,
            {"regenerate": self._regenerate_deepseek},
        )

        # Главный сплиттер
        self._main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self._main_splitter.setObjectName("rp_main_splitter")
        self._main_splitter.setStyleSheet(SPLITTER_QSS)
        self._main_splitter.setChildrenCollapsible(False)

        self._main_splitter.addWidget(deepseek_panel)
        self._main_splitter.addWidget(self.editor_panel)
        self._main_splitter.addWidget(self.characters_panel)

        self._main_splitter.setStretchFactor(0, 1)
        self._main_splitter.setStretchFactor(1, 2)
        self._main_splitter.setStretchFactor(2, 1)

        root_layout.addWidget(self._main_splitter)

        self._apply_all_preferences(update_toolbar_defaults=True)
        self._navigate_deepseek()

        self.output_editor.setFocus()

    def _ensure_initial_setting(self) -> None:
        """Если сеттингов нет — создаёт базовый и сохраняет его на диск.

        Избавляет пользователя от необходимости редактировать JSON руками
        при первом запуске. Дальше он может переименовать/удалить/дополнить
        сеттинг через «Настройки → Сеттинги».
        """
        if self.setting_titles:
            return

        default_entry = SettingEntry(title="Мой сеттинг")
        try:
            self._settings_store.save(
                [default_entry],
                self._settings_store.default_chat_url,
            )
        except (ValueError, OSError) as exc:
            QMessageBox.critical(
                self,
                "Первый запуск",
                f"Не удалось создать первый сеттинг:\n{exc}",
            )
            return

        self._settings_store.reload()
        self._apply_settings_store(self._settings_store)

    def _lookup_lore_for_store(self, prompt_key: str, character_name: str) -> dict | None:
        """Провайдер для CharactersStore: возвращает метаданные персонажа из лорбука."""
        entry = self._settings_store.find_entry_by_title(prompt_key)
        if entry is None:
            return None
        lore = entry.find_character(character_name)
        if lore is None:
            return None
        return lore.to_dict()

    def _on_world_state_received(self, meta_content: str) -> None:
        """Принимает строку вида 'Гров, Дорсет, поместье Мракс — 13:20, 02.06.1980'."""
        if not meta_content:
            return

        if "—" in meta_content:
            location_raw, _, dt_raw = meta_content.partition("—")
        else:
            location_raw, dt_raw = meta_content, ""

        world_date = parse_world_date(dt_raw)
        iso_date = world_date.isoformat() if world_date else ""

        self.characters_store.update_world_state(
            self.current_prompt_key,
            iso_date=iso_date,
            location=location_raw.strip(),
            datetime_raw=dt_raw.strip(),
        )

    def _apply_all_preferences(self, *, update_toolbar_defaults: bool = False) -> None:
        prefs = self._prefs_store.preferences
        app = QApplication.instance()
        if app is not None:
            apply_preferences_to_app(app, prefs)
        self.output_editor.apply_preferences(prefs, update_toolbar_defaults=update_toolbar_defaults)
        self.deepseek.apply_preferences(prefs)
        apply_panel_ui_fonts(self.editor_panel)
        apply_panel_ui_fonts(self.characters_panel)

    def _send_to_deepseek(self, text: str):
        """Отправить текст в DeepSeek WebView."""
        if hasattr(self, 'deepseek'):
            self.deepseek.send_text(text)

    def _regenerate_deepseek(self):
        """Вызывается по Ctrl+R в панели DeepSeek: перегенерировать ответ."""
        if hasattr(self, 'deepseek'):
            self.deepseek.regenerate_response()

    def _on_editor_font_size_changed(self, point_size: int) -> None:
        prefs = self._prefs_store.preferences
        if prefs.font_pt_editor == point_size:
            return
        prefs.font_pt_editor = point_size
        self._prefs_store.save(prefs)
        app = QApplication.instance()
        if app is not None:
            apply_preferences_to_app(app, prefs)

    # Обработчики
    def _apply_settings_store(self, store: SettingsPromptsStore) -> None:
        self.setting_titles = store.get_settings_titles()
        self.chat_urls = store.chat_urls_by_title()
        self.default_chat_url = store.default_chat_url
        self.warning_prompts = store.warning_prompts_by_title()

    def _open_preferences(self) -> None:
        dialog = AppPreferencesDialog(self._prefs_store, parent=self, initial_prompt_key=self.current_prompt_key)
        dialog.preferences_saved.connect(self._on_preferences_saved)
        dialog.settings_saved.connect(self._reload_settings_from_disk)
        dialog.setting_activated.connect(self._on_setting_activated)
        dialog.exec()

    def _on_setting_activated(self, title: str) -> None:
        """Переключает приложение на указанный сеттинг (после сохранения в диалоге)."""
        if not title or title not in self.setting_titles:
            return
        self.editor_panel.refresh_settings_titles(self.setting_titles, select_key=title)
        if title != self.current_prompt_key:
            self._on_prompt_changed(title)

    def _on_preferences_saved(self) -> None:
        self._apply_all_preferences(update_toolbar_defaults=True)

    def _sync_all_player_characters(self) -> None:
        for entry in self._settings_store.entries:
            names = [c.full_name for c in entry.player_characters() if c.full_name]
            if not names:
                # Лорбук ещё не заполнен — не стираем существующие данные
                continue
            self.characters_store.sync_player_characters(entry.title, names)

    def _reload_settings_from_disk(self) -> None:
        self._settings_store.reload()
        self._apply_settings_store(self._settings_store)
        self._sync_all_player_characters()

        if not self.setting_titles:
            QMessageBox.warning(
                self, "Сеттинги",
                "После сохранения не осталось ни одного сеттинга.",
            )
            return

        key = self.current_prompt_key
        if key not in self.setting_titles:
            key = next(iter(self.setting_titles))

        # Обновляем комбобокс, но переключение — на усмотрение _on_setting_activated.
        self.editor_panel.refresh_settings_titles(self.setting_titles, select_key=key)

        # Если ключ остался тем же — обновим контекст (мета/варнинг могли измениться).
        if key == self.current_prompt_key:
            self.warning_prompt = self.warning_prompts.get(key, "")
            current_char = self.characters_panel.get_current_character()
            self.output_editor.set_context(current_char, self.warning_prompt)

    def _on_prompt_changed(self, new_key: str) -> None:
        if new_key not in self.setting_titles:
            return
        self.current_prompt_key = new_key
        self.warning_prompt = self.warning_prompts.get(new_key, "")

        settings = QSettings("RPFormatter", "App")
        settings.setValue("last_setting", new_key)

        new_store = TabDraftsStore(settings=settings, setting_id=new_key)
        self.output_editor.set_tabs_store(new_store)

        self.characters_panel.set_prompt_key(new_key)
        current_char = self.characters_panel.get_current_character()
        self.output_editor.set_context(current_char, self.warning_prompt)
        self.output_editor.set_prompt_key(new_key)
        self._navigate_deepseek()

    def _on_character_selected(self, character_name: str) -> None:
        self.output_editor.set_context(character_name, self.warning_prompt)

    def _on_characters_updated(self) -> None:
        current_char = self.characters_panel.get_current_character()
        self.output_editor.set_context(current_char, self.warning_prompt)

    def _navigate_deepseek(self) -> None:
        url = self.chat_urls.get(self.current_prompt_key) or self.default_chat_url
        self.deepseek.navigate(url)

    def closeEvent(self, event) -> None:
        self.characters_store.save()
        super().closeEvent(event)