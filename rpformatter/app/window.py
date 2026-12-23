"""Главное окно приложения: композиционный корень Fabula.

Модуль собирает вместе все фичи — редактор, персонажей, чат DeepSeek —
и связывает их сигналы. Никакой бизнес-логики здесь нет: только
создание объектов, подписка на события и маршрутизация данных между
слоями.

Разделение обязанностей:

- **Сторы** (``core.stores``) — персистентность данных.
- **Фичи** (``features.*``) — UI и логика конкретных доменов.
- **Тема** (``app.theme``) — QSS, шрифты, палитра.
- **Этот модуль** — glue-код: сначала создаёт объекты в правильном
  порядке, затем подключает сигналы к обработчикам.

При добавлении новой фичи достаточно: создать её виджет, добавить
в сплиттер и подписать на нужные сигналы других фич. Никаких
наследований и базовых классов — только композиция.
"""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, QThreadPool, QTimer, QUrl
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QVBoxLayout,
    QWidget, QTabWidget, QScrollArea,
)

from rpformatter.app.theme import (
    CHAT_QSS,
    EDITOR_QSS,
    SPLITTER_QSS,
    apply_panel_ui_fonts,
    apply_preferences_to_app,
)
from rpformatter.core.stores.app_preferences_store import AppPreferencesStore
from rpformatter.core.stores.build_history_store import BuildHistoryStore
from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.settings_prompts_store import SettingEntry, SettingsPromptsStore
from rpformatter.core.stores.tab_drafts_store import TabDraftsStore
from rpformatter.core.world_time import parse_world_date
from rpformatter.features.characters.ui.panels.characters_panel import CharactersPanel
from rpformatter.features.deepseek.ui.history_dialog import ChatHistoryDialog
from rpformatter.features.deepseek.ui.webview import DeepSeekWebContainer
from rpformatter.features.editor.panels.editor_panel import EditorPanel
from rpformatter.features.editor.ui.widgets.output_editor import OutputEditor
from rpformatter.features.google_ai.ui.webview import GoogleAIWebContainer
from rpformatter.features.prompt_builder.ui.dialog import PromptBuilderDialog
from rpformatter.features.settings.ui.dialogs.app_preferences_dialog import AppPreferencesDialog
from rpformatter.shared.shortcuts.shortcuts import ShortcutCenter


class RPFormatterWindow(QMainWindow):
    """Главное окно: три панели и связка между ними.

    Раскладка — горизонтальный :class:`QSplitter` с тремя слотами:

    - **DeepSeek** (``features.deepseek``) — WebView с чатом.
    - **Editor** (``features.editor``) — редактор RP-текста.
    - **Characters** (``features.characters``) — список персонажей
      и информация о текущем.

    Сторы создаются в порядке зависимостей:

    1. :class:`SettingsPromptsStore` — данные сеттингов, нужны почти всем.
    2. :class:`CharactersStore` — персонажи, зависит от лорбука сеттинга.
    3. :class:`TabDraftsStore` — вкладки редактора, привязаны к сеттингу.
    4. :class:`BuildHistoryStore` — история сборок, не зависит от сеттинга.

    Окно отвечает за три сценария переключения данных:

    - Смена **сеттинга** — меняются лорбук, URL чата, вкладки, warning.
    - Смена **активного персонажа** — меняется контекст для шаблонов.
    - Обновление **настроек** — переприменяется тема и шрифты.

    Args:
        prefs_store: Хранилище пользовательских настроек. Если ``None`` —
            создаётся новое со значениями по умолчанию.
    """

    def __init__(self, prefs_store: AppPreferencesStore | None = None):
        super().__init__()
        self.setWindowTitle("Fabula — RolePlay Formatter")
        self.setGeometry(100, 160, 1480, 700)
        self.setMinimumSize(1180, 660)
        self.showMaximized()

        self._prefs_store = prefs_store or AppPreferencesStore()

        # --- Сеттинги: базовый минимум, без которого приложение не работает
        self._settings_store = SettingsPromptsStore()

        self.setting_titles: list[str] = []
        self.chat_urls: dict[str, str] = {}
        self.default_chat_url: str = ""
        self.google_ai_urls: dict[str, str] = {}
        self.default_google_ai_url: str = ""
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
        self.current_prompt_key = (
            last_setting if last_setting in self.setting_titles else self.setting_titles[0]
        )
        self.warning_prompt = self.warning_prompts[self.current_prompt_key]

        # --- Сторы, зависящие от сеттинга и QSettings
        self.characters_store = CharactersStore(
            settings=app_settings,
            lore_lookup=self._lookup_lore_for_store,
        )
        self.tabs_store = TabDraftsStore(
            settings=app_settings, setting_id=self.current_prompt_key
        )
        self.tabs_store.migrate_legacy_draft(
            str(app_settings.value("draft_text", "") or "")
        )
        self.history_store = BuildHistoryStore()

        # --- Единый центр хоткеев: живёт столько же, сколько окно
        self._shortcut_center = ShortcutCenter()

        # --- Центральный виджет и корневой layout
        central = QWidget()
        central.setObjectName("rp_central")
        central.setStyleSheet(EDITOR_QSS)
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Панель персонажей (правая колонка)
        self.characters_panel = CharactersPanel(
            self.characters_store,
            shortcut_center=self._shortcut_center,
        )
        self.characters_panel.setMinimumWidth(300)
        self.characters_panel.setMaximumWidth(560)
        self.characters_panel.set_prompt_key(self.current_prompt_key)
        self.characters_panel.character_selected.connect(self._on_character_selected)
        self.characters_panel.characters_updated.connect(self._on_characters_updated)

        # --- Редактор (центральная колонка)
        self.output_editor = OutputEditor(
            history_store=self.history_store,
            tabs_store=self.tabs_store,
            characters_store=self.characters_store,
            shortcut_center=self._shortcut_center,
        )
        self.output_editor.set_prompt_key(self.current_prompt_key)
        self.output_editor.set_context(
            current_character=self.characters_panel.get_current_character(),
            warning_prompt=self.warning_prompt,
        )
        self.output_editor.send_to_deepseek_requested.connect(self._send_to_deepseek)
        self.output_editor.editor_font_size_changed.connect(
            self._on_editor_font_size_changed
        )

        # --- Панель-обёртка редактора с выбором сеттинга сверху
        self.editor_panel = EditorPanel(
            output_editor=self.output_editor,
            settings_titles=self.setting_titles,
            current_prompt_key=self.current_prompt_key,
            on_prompt_changed_callback=self._on_prompt_changed,
            on_manage_settings_callback=self._open_preferences,
        )

        # --- Левая колонка: вкладки DeepSeek и Google AI Mode
        deepseek_panel = QWidget()
        deepseek_panel.setObjectName("rp_deepseek_panel")
        deepseek_panel.setStyleSheet(CHAT_QSS)
        deepseek_panel.setMinimumWidth(450)

        dp_layout = QVBoxLayout(deepseek_panel)
        dp_layout.setContentsMargins(0, 0, 0, 0)
        dp_layout.setSpacing(0)

        self.deepseek = DeepSeekWebContainer(parent=deepseek_panel)
        self.deepseek.world_state_bridge.worldStateReceived.connect(
            self._on_world_state_received
        )

        self.google_ai = GoogleAIWebContainer(parent=deepseek_panel)

        self._left_tabs = QTabWidget(deepseek_panel)
        self._left_tabs.setDocumentMode(True)
        self._left_tabs.addTab(self.deepseek, "DeepSeek")
        self._left_tabs.addTab(self.google_ai, "Google AI (OOC-контроль)")
        self._left_tabs.currentChanged.connect(self._on_left_tab_changed)

        dp_layout.addWidget(self._left_tabs, stretch=1)

        self._shortcut_center.bind_group(
            "window",
            self,
            {
                "regenerate": self._regenerate_deepseek,
                "open_devtools": self.deepseek.open_devtools,
                "chat_history": self._open_chat_history,
            },
        )

        # --- Главный сплиттер: порядок слева направо = DeepSeek | Editor | Characters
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

        # --- Применяем настройки и открываем чат
        self._apply_all_preferences(update_toolbar_defaults=True)
        self._navigate_deepseek()
        self._navigate_google_ai()
        self._push_avatars_to_webview()

        self.output_editor.setFocus()
        QTimer.singleShot(0, self._apply_responsive_sizes)

    def _open_chat_history(self) -> None:
        self.deepseek.web_view.page().runJavaScript(
            "if (window.__rpRefreshHistory) window.__rpRefreshHistory();"
        )
        QTimer.singleShot(120, self._show_chat_history_dialog)

    def _show_chat_history_dialog(self) -> None:
        msgs = self.deepseek.get_all_messages()
        dlg = ChatHistoryDialog(msgs, self)
        dlg.exec()

    def _on_left_tab_changed(self, index: int) -> None:
        if index == 1:
            self.google_ai.ensure_loaded()

    def _send_last_reply_to_google_ai(self) -> None:
        """Забирает последний пост DeepSeek, переключает вкладку на Google AI и вставляет запрос на OOC."""

        def _on_text(last_text: str) -> None:
            if not last_text:
                QMessageBox.information(self, "Google AI", "Не найден последний ответ DeepSeek.")
                return

            setting_name = self.current_prompt_key
            prompt = (
                f"Контекст РП-сеттинга: «{setting_name}».\n"
                f"Проверь этот ответ нейросети на соответствие канону персонажей, логике сцены и незакрытым сюжетным веткам:\n\n"
                f"---\n{last_text}\n---\n\n"
                f"Если есть неточности в характерах, лоре или забытые детали — составь короткий, чёткий блок [OOC: ...] "
                f"для вставки в следующий ход, чтобы скорректировать поведение модели."
            )
            self._left_tabs.setCurrentIndex(1)
            self.google_ai.insert_prompt(prompt)

        self.deepseek.get_last_response(_on_text)

    # ================================================================
    # Инициализация первого запуска
    # ================================================================

    def _ensure_initial_setting(self) -> None:
        """Гарантирует, что в хранилище есть хотя бы один сеттинг.

        Вызывается один раз при старте окна. Если после загрузки
        ``settings_prompts.json`` список сеттингов пуст (первый запуск
        или пользователь вручную очистил файл), создаёт базовый
        сеттинг «Мой сеттинг» и сохраняет его на диск.

        Это избавляет пользователя от необходимости редактировать JSON
        вручную при первом запуске. Дальше он может переименовать,
        дополнить или удалить сеттинг через «Настройки → Сеттинги».

        Ошибки записи (нет прав, диск занят) не поднимаются как
        исключения — показывается диалог, и окно продолжает инициализацию.
        Внешний код проверит ``self.setting_titles`` после вызова.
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

    # ================================================================
    # Провайдеры для сторов
    # ================================================================

    def _lookup_lore_for_store(
            self, prompt_key: str, character_name: str
    ) -> dict | None:
        """Провайдер метаданных персонажа для :class:`CharactersStore`.

        Стор не знает про лорбук сеттинга — он получает данные через
        этот колбэк. Метод ищет запись в ``SettingsPromptsStore`` и
        возвращает её как словарь.

        Args:
            prompt_key: Название сеттинга, к которому относится персонаж.
            character_name: Полное имя персонажа (имя + фамилия).

        Returns:
            Словарь с полями ``first_name``, ``last_name``, ``birth_date``,
            ``gender``, ``is_player_character``, ``notes``. Или ``None``,
            если сеттинг или персонаж не найдены.
        """
        entry = self._settings_store.find_entry_by_title(prompt_key)
        if entry is None:
            return None
        lore = entry.find_character(character_name)
        if lore is None:
            return None
        return lore.to_dict()

    # ================================================================
    # Обработчики внешних сигналов
    # ================================================================

    def _on_world_state_received(self, meta_content: str) -> None:
        """Реагирует на мета-блок, пришедший из JS-моста DeepSeek.

        Мета-блок — это строка, которую DeepSeek пишет в конце ответа
        в формате ``<локация> — <время>, <дата>``. Метод разбирает её
        на две части, пытается извлечь календарную дату и сохраняет
        всё в :class:`CharactersStore`.

        Args:
            meta_content: Сырая строка мета-блока. Пустая строка
                игнорируется.
        """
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

    def _on_preferences_saved(self) -> None:
        """Переприменяет настройки после сохранения в диалоге.

        Сигнал :attr:`AppPreferencesDialog.preferences_saved`. Обновляет
        шрифты, QSS, а также значения по умолчанию для чекбоксов тулбара.
        """
        self._apply_all_preferences(update_toolbar_defaults=True)

    def _on_setting_activated(self, title: str) -> None:
        """Переключает активный сеттинг после сохранения в диалоге.

        Сигнал :attr:`AppPreferencesDialog.setting_activated`. Приходит,
        когда пользователь выбрал другой сеттинг в диалоге настроек.
        Метод синхронизирует комбобокс редактора и, если сеттинг реально
        изменился, вызывает полный цикл переключения.

        Args:
            title: Название сеттинга. Игнорируется, если его нет в
                актуальном списке (например, был удалён при сохранении).
        """
        if not title or title not in self.setting_titles:
            return
        self.editor_panel.refresh_settings_titles(self.setting_titles, select_key=title)
        if title != self.current_prompt_key:
            self._on_prompt_changed(title)


    def _on_editor_font_size_changed(self, point_size: int) -> None:
        """Сохраняет новый размер шрифта редактора из Ctrl+Wheel.

        Сигнал :attr:`OutputEditor.editor_font_size_changed`. Изменение
        идёт от пользователя в редакторе, но затрагивает настройки,
        общие для всего приложения.

        Args:
            point_size: Новый размер в пунктах.
        """
        prefs = self._prefs_store.preferences
        if prefs.font_pt_editor == point_size:
            return
        prefs.font_pt_editor = point_size
        self._prefs_store.save(prefs)
        app = QApplication.instance()
        if app is not None:
            apply_preferences_to_app(app, prefs)

    def _on_character_selected(self, character_name: str) -> None:
        """Обновляет контекст редактора при выборе персонажа.

        Сигнал :attr:`CharactersPanel.character_selected`. Контекст
        используется шаблонами (``{CurrentCharacter}``) и вставками
        реплик/действий.

        Args:
            character_name: Полное имя выбранного персонажа.
        """
        self.output_editor.set_context(character_name, self.warning_prompt)

    def _on_characters_updated(self) -> None:
        """Синхронизирует контекст редактора после правок в панели персонажей.

        Сигнал :attr:`CharactersPanel.characters_updated`. Возникает
        при переключении активного персонажа или после обновления
        деталей. Берём актуальное имя из панели, а не из аргумента —
        сигнал без параметра.
        """
        current_char = self.characters_panel.get_current_character()
        self.output_editor.set_context(current_char, self.warning_prompt)

    # ================================================================
    # Управление сеттингом
    # ================================================================

    def _on_prompt_changed(self, new_key: str) -> None:
        """Переключает приложение на другой сеттинг.

        Меняет всё, что привязано к сеттингу:

        - активный ключ и warning;
        - хранилище вкладок редактора;
        - панель персонажей;
        - контекст редактора;
        - URL чата DeepSeek.

        Args:
            new_key: Название сеттинга. Игнорируется, если его нет
                в актуальном списке.
        """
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
        self._navigate_google_ai()
        self._push_avatars_to_webview()

    def _apply_settings_store(self, store: SettingsPromptsStore) -> None:
        """Считывает сеттинги из хранилища в локальные поля окна.

        Результат — четыре снимка: список названий, карта URL чатов,
        URL по умолчанию и карта warning-промптов. Все они нужны
        обработчикам переключения сеттинга и навигации DeepSeek.

        Args:
            store: Хранилище сеттингов. Предполагается уже загруженным
                с диска.
        """
        self.setting_titles = store.get_settings_titles()
        self.chat_urls = store.chat_urls_by_title()
        self.default_chat_url = store.default_chat_url
        self.google_ai_urls: dict[str, str] = {}
        self.default_google_ai_url: str = ""
        self.warning_prompts = store.warning_prompts_by_title()

    def _reload_settings_from_disk(self) -> None:
        """Перечитывает сеттинги после сохранения через диалог настроек.

        Сигнал :attr:`AppPreferencesDialog.settings_saved`. Диалог
        правил файл на диске, но окно держит свой снимок в памяти —
        его нужно обновить. Также синхронизирует лорбук с characters-
        стором: если пользователь добавил/удалил управляемых персонажей,
        это надо отразить в панели справа.

        Обрабатывает случай, когда пользователь удалил текущий сеттинг:
        переключается на первый доступный.
        """
        self._settings_store.reload()
        self._apply_settings_store(self._settings_store)
        self._sync_all_player_characters()

        if not self.setting_titles:
            QMessageBox.warning(
                self,
                "Сеттинги",
                "После сохранения не осталось ни одного сеттинга.",
            )
            return

        key = self.current_prompt_key
        if key not in self.setting_titles:
            key = next(iter(self.setting_titles))

        # Обновляем комбобокс, но переключение — на усмотрение _on_setting_activated (пришло ли событие от диалога).
        self.editor_panel.refresh_settings_titles(self.setting_titles, select_key=key)
        self._push_avatars_to_webview()

        # Если ключ остался тем же — обновим контекст: мета/warning могли измениться.
        if key == self.current_prompt_key:
            self.warning_prompt = self.warning_prompts.get(key, "")
            current_char = self.characters_panel.get_current_character()
            self.output_editor.set_context(current_char, self.warning_prompt)

    def _sync_all_player_characters(self) -> None:
        """Синхронизирует список управляемых персонажей во всех сеттингах.

        Для каждого сеттинга берёт из лорбука записи с флагом
        ``is_player_character`` и передаёт их имена в
        :class:`CharactersStore`. Стор обновляет свои данные, не трогая
        уже накопленные наряды и метаданные.

        Сеттинги с пустым списком управляемых персонажей пропускаются —
        это защита от случайного стирания данных, если пользователь
        ещё не заполнил лорбук.
        """
        for entry in self._settings_store.entries:
            names = [c.full_name for c in entry.player_characters() if c.full_name]
            if not names:
                # Лорбук ещё не заполнен — не стираем существующие данные
                continue
            self.characters_store.sync_player_characters(entry.title, names)

    # ================================================================
    # Действия и навигация
    # ================================================================

    def _open_preferences(self) -> None:
        """Открывает диалог настроек приложения.

        Создаёт новый экземпляр :class:`AppPreferencesDialog` при каждом
        вызове и подключает четыре сигнала: сохранение предпочтений,
        сохранение сеттингов, активация сеттинга из диалога и запрос
        на создание промпта для нового сеттинга.
        """
        dialog = AppPreferencesDialog(
            self._prefs_store,
            parent=self,
            initial_prompt_key=self.current_prompt_key,
        )
        dialog.preferences_saved.connect(self._on_preferences_saved)
        dialog.settings_saved.connect(self._reload_settings_from_disk)
        dialog.setting_activated.connect(self._on_setting_activated)
        dialog.prompt_builder_requested.connect(self._on_prompt_builder_requested)
        dialog.exec()

    def _on_prompt_builder_requested(self, entry_id: str) -> None:
        """Открывает Prompt Builder после создания нового сеттинга.

        Сигнал :attr:`AppPreferencesDialog.prompt_builder_requested`
        приходит, когда пользователь нажал «+» во вкладке «Сеттинги».
        Диалог уже создал запись в ``settings_prompts.json`` и
        переключил форму на неё — остаётся предложить собрать промпт.

        Аргумент ``entry_id`` сейчас не используется: PromptBuilderDialog
        не привязан к конкретному сеттингу. Оставлен на будущее, когда
        черновики промптов будут сохраняться per-setting.

        Args:
            entry_id: Идентификатор только что созданного сеттинга.
        """
        dialog = PromptBuilderDialog(parent=self)
        dialog.prompt_created.connect(self._on_prompt_created)
        dialog.exec()

    def _on_prompt_created(self, text: str) -> None:
        """Вставляет готовый промпт в редактор.

        Сигнал :attr:`PromptBuilderDialog.prompt_created`. Переключаемся
        на вкладку «Редактор» — иначе текст уйдёт в активную заметку,
        что обычно не то, чего ждёт пользователь. Затем вставляем текст
        в позицию курсора.

        Args:
            text: Готовый текст промпта, собранный Prompt Builder.
        """
        if not text:
            return
        self.output_editor.switch_to_editor_tab()
        self.output_editor.insert_into_active_tab(text)

    def _apply_all_preferences(
            self, *, update_toolbar_defaults: bool = False
    ) -> None:
        """Применяет пользовательские настройки ко всем компонентам окна.

        Вызывается при старте и после сохранения настроек. Обновляет:

        - глобальную тему и шрифт приложения;
        - шрифт и поведение редактора;
        - зум и размер шрифта DeepSeek WebView;
        - шрифты панели редактора и панели персонажей.

        Args:
            update_toolbar_defaults: Если True — дополнительно
                синхронизирует значения чекбоксов тулбара с настройками
                по умолчанию. Обычно нужно после открытия диалога
                настроек, чтобы чекбоксы «Предупреждение» и подобные
                перечитали новые дефолты.
        """
        prefs = self._prefs_store.preferences
        app = QApplication.instance()
        if app is not None:
            apply_preferences_to_app(app, prefs)
        self.output_editor.apply_preferences(
            prefs, update_toolbar_defaults=update_toolbar_defaults
        )
        self.deepseek.apply_preferences(prefs)
        apply_panel_ui_fonts(self.editor_panel)
        apply_panel_ui_fonts(self.characters_panel)

    # ================================================================
    # Адаптивные размеры
    # ================================================================

    def _apply_responsive_sizes(self) -> None:
        """Подгоняет пропорции сплиттеров под ширину экрана.

        Решает две задачи:

        1. **Горизонтальный сплиттер** — пропорции колонок зависят от
           ширины экрана: на FullHD (1920) и на ультравайде (2560+)
           «идеальные» доли разные, иначе на широком мониторе колонка
           персонажей раздувается, а на FullHD — наоборот, зажимается.
        2. **Внутренний вертикальный сплиттер панели персонажей** —
           info-панель получает высоту «по контенту», список забирает
           всё остальное. Без этого Qt делит высоту 50/50, и под
           карточками info-панели остаётся пустота.
        """
        screen = QApplication.primaryScreen()
        avail_w = screen.availableGeometry().width() if screen else 1920

        # Доли колонок DeepSeek | Characters. Editor — остаток.
        if avail_w >= 3200:
            # Очень широкие (ultrawide 4K / 21:9 4K)
            ds_ratio, ch_ratio = 0.24, 0.17
        elif avail_w >= 2400:
            # Ultrawide (2560x1080, 3440x1440 и т.п.)
            ds_ratio, ch_ratio = 0.27, 0.19
        elif avail_w >= 1600:
            # FullHD
            ds_ratio, ch_ratio = 0.30, 0.21
        else:
            # HD / ноутбуки 1366–1440
            ds_ratio, ch_ratio = 0.33, 0.22

        total_w = max(self.width(), avail_w)
        ds = max(450, min(int(total_w * ds_ratio), 1100))
        ch = max(300, min(int(total_w * ch_ratio), 560))
        ed = max(500, total_w - ds - ch)

        self._main_splitter.setSizes([ds, ed, ch])

        # Внутренний вертикальный сплиттер CharactersPanel:
        # info-панель = по контенту, список = всё остальное.
        for sp in self.characters_panel.findChildren(QSplitter):
            if sp.orientation() != Qt.Orientation.Vertical or sp.count() < 2:
                continue
            top = sp.widget(0)
            target = self._measure_info_panel_height(top)
            # Ограничиваем разумным максимумом, чтобы список не уехал за экран.
            max_top = max(260, int(self.height() * 0.5))
            target = min(target, max_top)
            sp.setStretchFactor(0, 0)
            sp.setStretchFactor(1, 1)
            sp.setSizes([target, 10000])
            break

    def _measure_info_panel_height(self, top_widget: QWidget) -> int:
        """Прикидывает высоту info-панели по её контенту.

        Считает: высоту заголовков вне скролла + сумму высот карточек
        внутри `QScrollArea` + отступы. Возвращает значение, близкое
        к тому, сколько реально хочет показать панель.

        Args:
            top_widget: Верхний виджет вертикального сплиттера
                (обычно :class:`CurrentCharacterInfoPanel`).
        """
        total = 32  # внешние отступы info-панели

        # Заголовочная часть вне скролла: имя, бейдж возраста, роль.
        layout = top_widget.layout()
        if layout is not None:
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item is None:
                    continue
                w = item.widget()
                if w is not None and not isinstance(w, QScrollArea):
                    total += max(
                        w.sizeHint().height(),
                        w.minimumSizeHint().height(),
                    )

        # Карточки внутри скролла: meta_card + notes_card.
        for scroll in top_widget.findChildren(QScrollArea):
            inner = scroll.widget()
            if inner is None:
                continue
            inner_layout = inner.layout()
            if inner_layout is not None:
                for i in range(inner_layout.count()):
                    item = inner_layout.itemAt(i)
                    if item is None:
                        continue
                    w = item.widget()
                    if w is not None:
                        total += w.sizeHint().height() + 10  # отступ между карточками
            break

        return max(280, min(total, 600))

    def _navigate_deepseek(self) -> None:
        """Переводит WebView DeepSeek на URL текущего сеттинга.

        URL ищется в карте ``chat_urls``. Если у сеттинга нет своего
        адреса — используется ``default_chat_url``.
        """
        url = self.chat_urls.get(self.current_prompt_key) or self.default_chat_url
        self.deepseek.navigate(url)

    def _navigate_google_ai(self) -> None:
        """Переводит WebView Google AI на URL текущего сеттинга заранее в фоне."""
        url = self.google_ai_urls.get(self.current_prompt_key) or self.default_google_ai_url
        if hasattr(self.google_ai, "navigate"):
            self.google_ai.navigate(url)
        else:
            self.google_ai.web_view.load(QUrl(url))

    def _send_to_deepseek(self, text: str) -> None:
        """Отправляет текст из редактора в чат DeepSeek.

        Сигнал :attr:`OutputEditor.send_to_deepseek_requested`. Срабатывает
        по :kbd:`Ctrl+Shift+Enter`.

        Args:
            text: Собранный и оттипографированный текст.
        """
        if hasattr(self, "deepseek"):
            self.deepseek.send_text(text)

    def _regenerate_deepseek(self) -> None:
        """Перегенерирует ответ DeepSeek.

        Срабатывает по :kbd:`Ctrl+R`. Находит в WebView иконку
        регенерации через OpenCV-матчинг и кликает по ней.
        """
        if hasattr(self, "deepseek"):
            self.deepseek.regenerate_response()

    def _push_avatars_to_webview(self) -> None:
        """Собирает URL аватаров из лорбука текущего сеттинга и передает их в JS.

        Аватар пушится под каждым именем персонажа — и под полным именем,
        и под каждым псевдонимом. Так JS-сторона, которая матчит имена
        в тексте чата к аватарам, сработает на любую форму имени, которую
        указал пользователь.
        """
        entry = self._settings_store.find_entry_by_title(self.current_prompt_key)
        if not entry:
            self.deepseek.update_avatars({})
            return

        avatars: dict[str, str] = {}
        for char in entry.lore_characters:
            url = getattr(char, 'avatar_url', '').strip()
            if not url:
                continue
            for name in char.all_names():
                if name:
                    avatars[name] = url

        self.deepseek.update_avatars(avatars)

    # ================================================================
    # Жизненный цикл
    # ================================================================

    def closeEvent(self, event) -> None:
        """Сохраняет состояние и корректно завершает фоновые процессы.

        При закрытии окна необходимо:
        1. Сохранить данные (CharactersStore).
        2. Принудительно завершить глобальный Java-процесс LanguageTool.
        3. Очистить очередь фоновых задач и дождаться их завершения,
           чтобы Python-процесс не завис в диспетчере задач.

        Args:
            event: Событие закрытия Qt. Передаётся в базовый класс.
        """
        # 1. Сохраняем сторы
        self.characters_store.save()

        # 2. Останавливаем сервис проверки грамматики
        from rpformatter.features.editor.services.language_checker import LanguageCheckerManager
        LanguageCheckerManager.shutdown_shared_tool()

        # 3. Очищаем пул потоков (предотвращает зависание main.exe)
        pool = QThreadPool.globalInstance()
        pool.clear()
        pool.waitForDone(2000)  # Ждём до 2 секунд

        super().closeEvent(event)
