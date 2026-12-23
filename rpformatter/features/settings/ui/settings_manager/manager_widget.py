"""Виджет редактора сеттингов.

:class:`SettingsManagerWidget` — центральный редактор RP-сеттингов.
Слева список сеттингов с кнопками создания, дублирования и удаления,
а также поле «URL чата по умолчанию». Справа — вкладки с содержимым
выбранного сеттинга: основное, персонажи, сюжет, warning, превью.

Виджет работает в двух режимах:

- **Embedded** (``embedded=True``) — встраивается как вкладка в
  :class:`~rpformatter.features.settings.ui.dialogs.app_preferences_dialog.AppPreferencesDialog`.
  Внешние отступы маленькие, подвал с кнопками отсутствует —
  сохранение делает родительский диалог.
- **Standalone** (``embedded=False``) — открывается в отдельном окне
  :class:`~rpformatter.features.settings.ui.dialogs.settings_manager_dialog.SettingsManagerDialog`.
  Есть заголовок, подвал с кнопками «Сохранить» и «Отмена».

Правки живут в памяти до сохранения. При переключении между
сеттингами с несохранёнными правками виджет спрашивает подтверждение
и откатывает изменения через снимок
(:attr:`_form_snapshots`). При сохранении данные пишутся в
``settings_prompts.json`` через
:meth:`~rpformatter.core.stores.settings_prompts_store.SettingsPromptsStore.save`.

**Сигнал :attr:`prompt_builder_requested`.** Эмитится после создания
нового сеттинга через кнопку «+». Главное окно подписано на этот
сигнал и открывает :class:`~rpformatter.features.prompt_builder.ui.dialog.PromptBuilderDialog`.
Сам виджет не знает про prompt builder и про
:class:`~rpformatter.features.editor.ui.output_editor.OutputEditor` —
это осознанное разделение слоёв: ``SettingsManagerWidget`` остаётся
переиспользуемым в embedded-режиме, где ни того, ни другого нет.
"""

from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
    QTabWidget, QVBoxLayout, QWidget,
)

from rpformatter.app.theme import SETTINGS_DIALOG_QSS, apply_panel_ui_fonts
from rpformatter.core.stores.settings_prompts_store import SettingEntry, SettingsPromptsStore
from rpformatter.shared.ui.helpers import field_hint, icon_button, section_title
from .lore_section import LoreSection
from .story_section import StorySection


class SettingsManagerWidget(QWidget):
    """Редактор сеттингов: список слева, табы справа.

    Управляет всем жизненным циклом сеттингов в UI: загрузка из файла,
    создание, дублирование, удаление, редактирование полей. Сохраняет
    изменения на диск одним вызовом :meth:`try_save`.

    Снимки (:attr:`_form_snapshots`) позволяют откатить правки одного
    сеттинга, не задевая остальные. Снимок делается при переключении
    на сеттинг и используется в :meth:`_restore_current_from_snapshot`.
    """

    saved = Signal()
    """Сеттинги сохранены на диск. Слушатель должен перечитать файл."""

    current_setting_changed = Signal(str)
    """Активный сеттинг изменён. Аргумент — название.

    Эмитится после сохранения, когда меняется список. Главное окно
    по этому сигналу переключает приложение на новый сеттинг.
    """

    prompt_builder_requested = Signal(str)
    """Запрошено создание промпта для нового сеттинга.

    Аргумент — ``entry_id`` только что созданного сеттинга. Эмитится
    из :meth:`_add_entry` после того, как список и форма обновлены
    на новый сеттинг. Главное окно подписано на этот сигнал и
    открывает :class:`~rpformatter.features.prompt_builder.ui.dialog.PromptBuilderDialog`.

    В embedded-режиме (внутри ``AppPreferencesDialog``) сигнал
    должен быть проброшен наружу — см. документацию
    ``AppPreferencesDialog``. Если проброс не сделан, диалог не
    откроется; создание сеттинга при этом работает как обычно.
    """

    def __init__(
            self,
            parent: QWidget | None = None,
            *,
            embedded: bool = False,
            initial_prompt_key: str | None = None,
    ) -> None:
        """Загружает сеттинги из файла и строит UI.

        Args:
            parent: Родительский виджет.
            embedded: ``True`` для встраивания как вкладки, ``False``
                для отдельного окна. Влияет на отступы и наличие
                подвала.
            initial_prompt_key: Название активного сеттинга на момент
                открытия. Если передан и найден — он будет выбран
                первым. Иначе выбирается первый сеттинг в списке.
        """
        super().__init__(parent)
        self.setObjectName("SettingsManagerWidget")
        self._embedded = embedded
        if embedded:
            self.setStyleSheet(SETTINGS_DIALOG_QSS)

        self._initial_prompt_key = initial_prompt_key
        self._store = SettingsPromptsStore()
        self._baseline = self._store.snapshot_entries()
        self._entries: list[SettingEntry] = deepcopy(self._baseline)
        self._default_chat_url = self._store.default_chat_url
        self._default_google_ai_url = self._store.default_google_ai_url
        self._current_id: str | None = None
        self._dirty = False
        self._loading_form = False
        self._rebuilding_list = False
        self._form_snapshots: dict[str, SettingEntry] = {}

        self._build_ui()
        apply_panel_ui_fonts(self)
        self._rebuild_list(select_first=True)

        initial_id = self._find_id_by_title(initial_prompt_key) if initial_prompt_key else None
        self._rebuild_list(select_first=(initial_id is None), select_id=initial_id)

    # ---------------------------------------------------------- публичное

    def is_dirty(self) -> bool:
        """Возвращает ``True``, если есть несохранённые изменения.

        Учитывает как правки отдельных сеттингов, так и изменения
        списка (создание, удаление, дублирование).
        """
        return self._dirty

    def try_save(self) -> bool:
        """Сохраняет сеттинги на диск.

        Собирает актуальные данные из формы, вычисляет переименования
        через :meth:`SettingsPromptsStore.detect_renames` и пишет файл.
        Обрабатывает две категории ошибок:

        - :class:`ValueError` — ошибки валидации (пустое название,
          дубликат). Показывает предупреждение и возвращает ``False``.
        - :class:`OSError` — проблемы с файловой системой.
          Показывает критическую ошибку и возвращает ``False``.

        После успешной записи обновляет baseline и снимки, сбрасывает
        флаг dirty, эмитит :attr:`saved` и (если активный сеттинг
        сохранился) :attr:`current_setting_changed`.

        Если виджет не embedded — показывает информационное сообщение
        об успехе.

        Returns:
            ``True``, если сохранение прошло успешно.
        """
        self._flush_form_to_entry()
        default_deepseek_url = self.default_url_edit.text().strip()
        default_google_ai_url = self.default_google_url_edit.text().strip()
        try:
            renames = self._store.detect_renames(self._baseline, self._entries)
            self._store.save(self._entries, default_deepseek_url, default_google_ai_url, renames=renames)
        except ValueError as exc:
            QMessageBox.warning(self, "Проверка", str(exc))
            return False
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{exc}")
            return False

        self._baseline = self._store.snapshot_entries()
        self._entries = deepcopy(self._baseline)
        self._default_chat_url = self._store.default_chat_url
        self.default_url_edit.setText(self._default_chat_url)
        self._default_google_ai_url = self._store.default_google_ai_url
        self.default_google_url_edit.setText(self._default_google_ai_url)
        self._dirty = False
        self._rebuild_list(select_id=self._current_id)
        self._update_dirty_badge()
        self.saved.emit()

        current = self._entry_by_id(self._current_id) if self._current_id else None
        if current and current.title:
            self.current_setting_changed.emit(current.title)

        if not self._embedded:
            QMessageBox.information(self, "Сохранено", "Сеттинги обновлены.")
        return True

    def confirm_discard_if_dirty(self) -> bool:
        """Публичная обёртка для :meth:`_confirm_discard_if_dirty`.

        Нужна внешнему коду (например,
        :class:`~rpformatter.features.settings.ui.dialogs.settings_manager_dialog.SettingsManagerDialog`),
        чтобы проверить несохранённые правки при закрытии окна.
        """
        return self._confirm_discard_if_dirty()

    # ---------------------------------------------------------- UI

    def _build_ui(self) -> None:
        """Собирает корневую структуру: заголовок, сплиттер, подвал.

        Состав зависит от режима: в embedded нет заголовка и подвала,
        отступы меньше, заголовок «Сеттинги» не рисуется.
        """
        root = QVBoxLayout(self)
        root.setContentsMargins(*((8, 4, 8, 4) if self._embedded else (20, 18, 20, 16)))
        root.setSpacing(8 if self._embedded else 14)

        if not self._embedded:
            header = QHBoxLayout()
            title_col = QVBoxLayout()
            title_col.setSpacing(2)
            title = QLabel("Сеттинги")
            title.setObjectName("DialogTitle")
            subtitle = QLabel("Промпты, чаты DeepSeek, лорбук и предупреждения")
            subtitle.setObjectName("DialogSubtitle")
            title_col.addWidget(title)
            title_col.addWidget(subtitle)
            header.addLayout(title_col, stretch=1)

            self.dirty_badge = QLabel("")
            self.dirty_badge.setObjectName("DialogSubtitle")
            self.dirty_badge.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            header.addWidget(self.dirty_badge)
            root.addLayout(header)
        else:
            self.dirty_badge = QLabel("")
            self.dirty_badge.setObjectName("DialogSubtitle")
            self.dirty_badge.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            root.addWidget(self.dirty_badge)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_sidebar())
        splitter.addWidget(self._build_form_pane())
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([250, 750])
        root.addWidget(splitter, stretch=1)

        if not self._embedded:
            root.addLayout(self._build_footer())

        self._set_form_enabled(False)

    def _build_sidebar(self) -> QWidget:
        """Создаёт левую панель: список сеттингов и настройки URL.

        Список наполняется в :meth:`_rebuild_list`. Кнопки под списком
        — создание, дублирование, удаление. Поле URL по умолчанию —
        ниже, отдельной секцией.

        Returns:
            Виджет-сайдбар с вертикальным layout.
        """
        sidebar = QWidget()
        sidebar.setObjectName("SettingsSidebar")
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        layout.addWidget(QLabel("Список сеттингов"))
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("SettingsList")
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        layout.addWidget(self.list_widget, stretch=1)

        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.add_btn = icon_button("fa5s.plus", "Новый сеттинг", self._add_entry)
        self.dup_btn = icon_button("fa5s.copy", "Дублировать", self._duplicate_entry)
        self.del_btn = icon_button("fa5s.trash-alt", "Удалить", self._delete_entry, danger=True)
        for btn in (self.add_btn, self.dup_btn, self.del_btn):
            tools.addWidget(btn)
        tools.addStretch(1)
        layout.addLayout(tools)

        layout.addWidget(section_title("URL чата по умолчанию"))
        self.default_url_edit = QLineEdit()
        self.default_url_edit.setPlaceholderText("https://chat.deepseek.com/")
        self.default_url_edit.setText(self._default_chat_url)
        self.default_url_edit.textChanged.connect(self._mark_dirty)
        layout.addWidget(self.default_url_edit)

        layout.addWidget(section_title("URL Google AI по умолчанию"))
        self.default_google_url_edit = QLineEdit()
        self.default_google_url_edit.setPlaceholderText("https://google.com")
        self.default_google_url_edit.setText(self._default_google_ai_url)
        self.default_google_url_edit.textChanged.connect(self._mark_dirty)
        layout.addWidget(self.default_google_url_edit)

        path_hint = field_hint(f"Файл: {self._store.path}")
        layout.addWidget(path_hint)
        return sidebar

    def _build_form_pane(self) -> QWidget:
        """Создаёт правую панель со вкладками.

        Пять вкладок: основное, персонажи, сюжет, warning, превью.
        Секции персонажей и заметок — отдельные виджеты, они
        подписаны на :meth:`_mark_dirty` через свой сигнал
        :attr:`changed`.

        Returns:
            Виджет-панель с вкладками и заглушкой для пустого состояния.
        """
        pane = QWidget()
        pane.setObjectName("SettingsFormPane")
        outer = QVBoxLayout(pane)
        outer.setContentsMargins(12, 8, 8, 8)
        outer.setSpacing(8)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        outer.addWidget(self.tabs, stretch=1)

        self.tabs.addTab(self._build_main_tab(), "Основное")

        self.lore_section = LoreSection()
        self.lore_section.changed.connect(self._mark_dirty)
        self.tabs.addTab(self.lore_section, "Персонажи")

        self.story_section = StorySection()
        self.story_section.changed.connect(self._mark_dirty)
        self.tabs.addTab(self.story_section, "Сюжет")

        self.tabs.addTab(self._build_warning_tab(), "Warning")
        self.tabs.addTab(self._build_preview_tab(), "Превью")

        self.empty_state = QLabel("Выберите сеттинг слева или создайте новый кнопкой «+»")
        self.empty_state.setObjectName("DialogSubtitle")
        self.empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.empty_state)
        self.empty_state.hide()
        return pane

    def _build_main_tab(self) -> QWidget:
        """Создаёт вкладку «Основное»: название и URL чата сеттинга."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        layout.addWidget(section_title("Название сеттинга"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Например, «Острые Козырьки»")
        self.title_edit.textChanged.connect(self._on_form_edited)
        layout.addWidget(self.title_edit)
        layout.addWidget(field_hint("Отображается в выпадающем списке редактора"))

        layout.addSpacing(8)

        layout.addWidget(section_title("Чат DeepSeek"))
        self.chat_url_edit = QLineEdit()
        self.chat_url_edit.setPlaceholderText("Ссылка на чат DeepSeek для этого сеттинга")
        self.chat_url_edit.textChanged.connect(self._on_form_edited)
        layout.addWidget(self.chat_url_edit)
        layout.addWidget(field_hint("Пусто — используется URL по умолчанию из левой панели"))

        layout.addSpacing(8)
        layout.addWidget(section_title("Чат Google AI (OOC-контроль)"))
        self.google_chat_url_edit = QLineEdit()
        self.google_chat_url_edit.setPlaceholderText("Ссылка на чат Google AI для этого сеттинга")
        self.google_chat_url_edit.textChanged.connect(self._on_form_edited)
        layout.addWidget(self.google_chat_url_edit)
        layout.addWidget(field_hint("Пусто — используется URL Google AI по умолчанию из левой панели"))

        layout.addStretch(1)
        return tab

    def _build_warning_tab(self) -> QWidget:
        """Создаёт вкладку «Warning»: текст предупреждения и счётчик символов."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(section_title("Предупреждение (warning)"))
        header.addStretch(1)
        self.warning_counter = QLabel("0 симв.")
        self.warning_counter.setObjectName("CharCounter")
        header.addWidget(self.warning_counter)
        layout.addLayout(header)

        layout.addWidget(field_hint(
            "Инструкции, о которых ИИ постоянно забывает в этой ролевой игре."
        ))

        self.warning_edit = QPlainTextEdit()
        self.warning_edit.setPlaceholderText(
            "Например: персонажи не существуют, чтобы игроку было комфортно."
        )
        self.warning_edit.textChanged.connect(self._on_form_edited)
        self.warning_edit.textChanged.connect(self._update_counters)
        layout.addWidget(self.warning_edit, stretch=1)
        return tab

    def _build_preview_tab(self) -> QWidget:
        """Создаёт вкладку «Превью»: скомпилированный дамп сеттинга.

        Дамп собирается методом
        :meth:`SettingEntry.compile_dump` — тот же формат идёт в промпт
        DeepSeek. Кнопка «Обновить» пересобирает дамп, «Копировать» —
        кладёт в буфер обмена.
        """
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(section_title("Итоговый дамп"))
        header.addStretch(1)

        refresh_btn = QPushButton("Обновить")
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self._refresh_preview)
        header.addWidget(refresh_btn)

        copy_btn = QPushButton("Копировать")
        copy_btn.setObjectName("PrimaryButton")
        copy_btn.clicked.connect(self._copy_preview_to_clipboard)
        header.addWidget(copy_btn)
        layout.addLayout(header)

        layout.addWidget(field_hint("Итоговый текст: этот блок пойдёт в промпт DeepSeek."))

        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setPlaceholderText("Нажмите «Обновить», чтобы собрать дамп.")
        layout.addWidget(self.preview_edit, stretch=1)
        return tab

    def _build_footer(self) -> QHBoxLayout:
        """Создаёт подвал с кнопками «Отмена» и «Сохранить».

        Вызывается только в режиме ``embedded=False``. В embedded-режиме
        подвал принадлежит родительскому диалогу.
        """
        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self._on_cancel)
        self.save_btn = QPushButton("Сохранить")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.clicked.connect(self._on_save)
        footer.addWidget(cancel_btn)
        footer.addWidget(self.save_btn)
        return footer

    # ---------------------------------------------------------- данные

    def _entry_by_id(self, entry_id: str | None) -> SettingEntry | None:
        """Находит сеттинг по идентификатору. ``None`` для пустого входа."""
        if not entry_id:
            return None
        for entry in self._entries:
            if entry.entry_id == entry_id:
                return entry
        return None

    def _find_id_by_title(self, title: str | None) -> str | None:
        """Находит идентификатор сеттинга по названию.

        Если название не передано или не найдено — ``None``.
        Используется для переключения на активный сеттинг при
        открытии виджета.
        """
        if not title:
            return None
        for entry in self._entries:
            if entry.title == title:
                return entry.entry_id
        return None

    def _list_item_for_id(self, entry_id: str) -> QListWidgetItem | None:
        """Находит элемент списка по идентификатору сеттинга.

        Возвращает ``None``, если сеттинг не отображается в списке
        (например, отфильтрован или удалён).
        """
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item and item.data(Qt.ItemDataRole.UserRole) == entry_id:
                return item
        return None

    def _rebuild_list(self, *, select_first: bool = False, select_id: str | None = None) -> None:
        """Перестраивает список сеттингов слева.

        На входе — приоритет выбора: если ``select_id`` передан и
        найден — выбирается он. Иначе — текущий активный. Иначе —
        первый при ``select_first=True``.

        Во время перестройки сигналы списка блокируются, чтобы
        программный выбор не обрабатывался как действие пользователя
        (иначе сработает :meth:`_on_item_changed` и спросит про
        несохранённые правки).

        Args:
            select_first: Выбрать первый элемент, если ничего другого
                не найдено.
            select_id: Идентификатор сеттинга для выбора. Приоритетнее
                остальных вариантов.
        """
        self._rebuilding_list = True
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for entry in self._entries:
            item = QListWidgetItem(entry.title or "Без названия")
            item.setData(Qt.ItemDataRole.UserRole, entry.entry_id)
            item.setToolTip(
                f"{entry.title}\nЧат: {entry.deepseek_chat_url or '(по умолчанию)'}"
            )
            self.list_widget.addItem(item)

        target_id = select_id or self._current_id
        row = 0
        if target_id:
            for i in range(self.list_widget.count()):
                if self.list_widget.item(i).data(Qt.ItemDataRole.UserRole) == target_id:
                    row = i
                    break
        elif select_first and self.list_widget.count():
            target_id = self.list_widget.item(0).data(Qt.ItemDataRole.UserRole)

        if self.list_widget.count():
            self.list_widget.setCurrentRow(row)
            self._current_id = self.list_widget.item(row).data(Qt.ItemDataRole.UserRole)
        else:
            self._current_id = None

        self._load_form_for_current()
        self.list_widget.blockSignals(False)
        self._rebuilding_list = False
        self._update_dirty_badge()

    def _set_form_enabled(self, enabled: bool) -> None:
        """Включает или отключает поля формы.

        Отключается, когда ни один сеттинг не выбран — тогда
        показывается заглушка :attr:`empty_state`, а поля пустые.
        """
        for widget in (
                self.title_edit,
                self.chat_url_edit,
                self.google_chat_url_edit,
                self.warning_edit,
                self.dup_btn,
                self.del_btn,
        ):
            widget.setEnabled(enabled)
        self.lore_section.setEnabled(enabled)
        self.story_section.setEnabled(enabled)
        self.empty_state.setVisible(not enabled)

    def _load_form_for_current(self) -> None:
        """Загружает данные активного сеттинга во все поля формы.

        Флаг :attr:`_loading_form` поднят на время загрузки, чтобы
        обработчики ``textChanged`` не пометили форму «изменённой» —
        программное заполнение полей не считается действием
        пользователя.

        Снимок сеттинга сохраняется в :attr:`_form_snapshots` — для
        возможного отката через :meth:`_restore_current_from_snapshot`.
        """
        self._loading_form = True
        entry = self._entry_by_id(self._current_id)
        if entry is None:
            self.title_edit.clear()
            self.chat_url_edit.clear()
            self.google_chat_url_edit.clear()
            self.warning_edit.clear()
            self.preview_edit.clear()
            self.lore_section.set_entry(None)
            self.story_section.set_entry(None)
            self._set_form_enabled(False)
            self._loading_form = False
            self._update_counters()
            return

        self._set_form_enabled(True)
        self._form_snapshots[entry.entry_id] = deepcopy(entry)
        self.title_edit.setText(entry.title)
        self.chat_url_edit.setText(entry.deepseek_chat_url)
        self.google_chat_url_edit.setText(entry.google_ai_chat_url)
        self.warning_edit.setPlainText(entry.warning_prompt)
        self.preview_edit.clear()
        self.lore_section.set_entry(entry)
        self.story_section.set_entry(entry)
        self._loading_form = False
        self._update_counters()

    def _flush_form_to_entry(self) -> None:
        """Синхронизирует поля формы с текущим ``SettingEntry``.

        Вызывается перед сохранением или переключением сеттинга.
        Обновляет заголовок и тултип элемента в списке слева —
        чтобы переименование сеттинга сразу было видно.
        """
        if self._loading_form or not self._current_id:
            return
        entry = self._entry_by_id(self._current_id)
        if entry is None:
            return
        entry.title = self.title_edit.text().strip() or "Без названия"
        entry.deepseek_chat_url = self.chat_url_edit.text().strip()
        entry.google_ai_chat_url = self.google_chat_url_edit.text().strip()

        item = self._list_item_for_id(self._current_id)
        if item is not None:
            item.setText(entry.title)
            item.setToolTip(
                f"{entry.title}\nЧат: {entry.deepseek_chat_url or '(по умолчанию)'}"
            )

    # ---------------------------------------------------------- превью

    def _refresh_preview(self) -> None:
        """Пересобирает дамп активного сеттинга.

        Сначала синхронизирует форму с ``SettingEntry`` (чтобы
        последние правки полей попали в дамп), потом вызывает
        :meth:`SettingEntry.compile_dump`.
        """
        entry = self._entry_by_id(self._current_id)
        if entry is None:
            self.preview_edit.clear()
            return
        self._flush_form_to_entry()
        self.preview_edit.setPlainText(entry.compile_dump())

    def _copy_preview_to_clipboard(self) -> None:
        """Копирует дамп в буфер обмена.

        Если поле пустое — сначала пересобирает дамп через
        :meth:`_refresh_preview`. Если и после этого пусто —
        ничего не делает.
        """
        text = self.preview_edit.toPlainText()
        if not text:
            self._refresh_preview()
            text = self.preview_edit.toPlainText()
        if not text:
            return
        QApplication.clipboard().setText(text)
        QMessageBox.information(self, "Скопировано", "Дамп скопирован в буфер обмена.")

    # ---------------------------------------------------------- служебное

    def _on_item_changed(self, current: QListWidgetItem | None, _previous) -> None:
        """Обрабатывает выбор другого сеттинга в списке.

        Пропускает вызовы во время программной перестройки списка
        (:attr:`_rebuilding_list`) и загрузки формы
        (:attr:`_loading_form`).

        Если есть несохранённые правки — спрашивает подтверждение.
        При отказе возвращает выделение на прежний элемент.

        Args:
            current: Новый выделенный элемент или ``None``.
            _previous: Предыдущий выделенный элемент (не используется).
        """
        if self._loading_form or self._rebuilding_list:
            return
        if not self._confirm_discard_if_dirty():
            self.list_widget.blockSignals(True)
            for i in range(self.list_widget.count()):
                item = self.list_widget.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == self._current_id:
                    self.list_widget.setCurrentRow(i)
                    break
            self.list_widget.blockSignals(False)
            return

        self._flush_form_to_entry()
        self._current_id = current.data(Qt.ItemDataRole.UserRole) if current else None
        self._load_form_for_current()

    def _on_form_edited(self) -> None:
        """Реагирует на изменение любого поля формы.

        Помечает виджет «изменённым», синхронизирует данные с текущим
        ``SettingEntry`` (чтобы список слева обновился) и обновляет
        счётчик символов.
        """
        if self._loading_form:
            return
        self._mark_dirty()
        self._flush_form_to_entry()
        self._update_counters()

    def _update_counters(self) -> None:
        """Обновляет счётчик символов в warning-поле."""
        self.warning_counter.setText(f"{len(self.warning_edit.toPlainText())} симв.")

    def _mark_dirty(self) -> None:
        """Помечает виджет «изменённым» и обновляет индикатор в заголовке."""
        self._dirty = True
        self._update_dirty_badge()

    def _update_dirty_badge(self) -> None:
        """Обновляет текст индикатора «есть несохранённые изменения»."""
        self.dirty_badge.setText("● Есть несохранённые изменения" if self._dirty else "")

    # ---------------------------------------------------------- CRUD сеттингов

    def _confirm_discard_if_dirty(self) -> bool:
        """Спрашивает подтверждение, если есть несохранённые правки.

        При подтверждении откатывает правки текущего сеттинга через
        снимок и сбрасывает флаг dirty.

        Returns:
            ``True``, если можно продолжать (правки откатили или их
            не было); ``False``, если пользователь отказался.
        """
        if not self._dirty:
            return True
        reply = QMessageBox.question(
            self,
            "Несохранённые изменения",
            "Отменить правки текущего сеттинга?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._restore_current_from_snapshot()
            self._dirty = False
            self._update_dirty_badge()
            return True
        return False

    def _restore_current_from_snapshot(self) -> None:
        """Откатывает правки текущего сеттинга к последнему снимку.

        Снимок делается в :meth:`_load_form_for_current` при выборе
        сеттинга. Правки, сделанные после этого, откатываются.
        """
        if not self._current_id:
            return
        snap = self._form_snapshots.get(self._current_id)
        entry = self._entry_by_id(self._current_id)
        if snap is None or entry is None:
            return
        entry.title = snap.title
        entry.deepseek_chat_url = snap.deepseek_chat_url
        entry.google_ai_chat_url = snap.google_ai_chat_url
        entry.warning_prompt = snap.warning_prompt
        entry.lore_characters = deepcopy(snap.lore_characters)
        entry.story_notes = deepcopy(snap.story_notes)
        self._load_form_for_current()

    def _add_entry(self) -> None:
        """Создаёт новый сеттинг с уникальным именем.

        Имя генерируется как «Новый сеттинг», «Новый сеттинг 2»,
        «Новый сеттинг 3» — до первого свободного. После добавления
        список перестраивается с выбором нового сеттинга, а затем
        эмитится :attr:`prompt_builder_requested` — главное окно
        откроет :class:`~rpformatter.features.prompt_builder.ui.dialog.PromptBuilderDialog`
        для нового сеттинга.
        """
        if not self._confirm_discard_if_dirty():
            return
        self._flush_form_to_entry()
        base = "Новый сеттинг"
        name = base
        n = 1
        titles = {e.title for e in self._entries}
        while name in titles:
            n += 1
            name = f"{base} {n}"
        entry = SettingEntry(title=name)
        self._entries.append(entry)
        self._mark_dirty()
        self._rebuild_list(select_id=entry.entry_id)
        self.prompt_builder_requested.emit(entry.entry_id)

    def _duplicate_entry(self) -> None:
        """Дублирует текущий сеттинг.

        Копирует название, URL чата, warning, лорбук и сюжетные
        заметки. Название копии получает суффикс «(копия)», при
        необходимости — дополнительные звёздочки для уникальности.
        """
        if not self._current_id:
            return
        self._flush_form_to_entry()
        source = self._entry_by_id(self._current_id)
        if source is None:
            return
        copy = SettingEntry(
            title=f"{source.title} (копия)",
            deepseek_chat_url=source.deepseek_chat_url,
            google_ai_chat_url=source.google_ai_chat_url,
            warning_prompt=source.warning_prompt,
            lore_characters=deepcopy(source.lore_characters),
            story_notes=list(source.story_notes),
        )
        titles = {e.title for e in self._entries}
        while copy.title in titles:
            copy.title += " *"
        self._entries.append(copy)
        self._mark_dirty()
        self._rebuild_list(select_id=copy.entry_id)

    def _delete_entry(self) -> None:
        """Удаляет текущий сеттинг после подтверждения.

        Последний сеттинг удалить нельзя — приложение должно
        оставаться с хотя бы одним. После удаления выбирается
        первый из оставшихся.

        Данные персонажей и заметок в других файлах (например, в
        ``characters_map`` стора персонажей) не трогаются — только
        запись в ``settings_prompts.json``. Об этом явно сказано в
        диалоге подтверждения.
        """
        if not self._current_id or len(self._entries) <= 1:
            QMessageBox.information(self, "Удаление", "Нельзя удалить последний сеттинг.")
            return
        entry = self._entry_by_id(self._current_id)
        if entry is None:
            return
        reply = QMessageBox.question(
            self,
            "Удалить сеттинг",
            f"Удалить «{entry.title}»?\n\nДанные персонажей и заметок в файлах останутся.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._entries = [e for e in self._entries if e.entry_id != self._current_id]
        self._current_id = None
        self._mark_dirty()
        self._rebuild_list(select_first=True)

    def _on_save(self) -> None:
        """Обработчик кнопки «Сохранить» в standalone-режиме.

        Делегирует в :meth:`try_save`, который делает всю работу.
        Отдельный метод — чтобы подключить его к сигналу кнопки
        одной строкой.
        """
        self.try_save()

    def _on_cancel(self) -> None:
        """Обработчик кнопки «Отмена» в standalone-режиме.

        Если есть несохранённые правки — спрашивает подтверждение.
        При подтверждении ищет родительский :class:`QDialog` и
        вызывает ``reject()`` — так закрытие идёт через диалог, а
        не через прямое ``hide``.
        """
        if self._dirty and not self._confirm_discard_if_dirty():
            return
        parent = self.parent()
        while parent is not None:
            if isinstance(parent, QDialog):
                parent.reject()
                return
            parent = parent.parent()
