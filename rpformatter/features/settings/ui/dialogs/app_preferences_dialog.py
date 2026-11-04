"""Единая панель настроек приложения.

:class:`AppPreferencesDialog` — композиционный диалог с семью вкладками:
шесть вкладок настроек приложения и одна — управление сеттингами.
Каждая вкладка самодостаточна: она умеет загрузить своё состояние из
:class:`~rpformatter.core.stores.app_preferences_store.AppPreferences`
и записать обратно через общий словарь.

Вкладки настроек приложения следуют общему контракту (см.
:class:`~rpformatter.features.settings.ui.preferences.base.PreferencesTab`):
метод ``load_from(prefs)`` для загрузки и ``collect_into(data)`` для
сохранения. Вкладка «Сеттинги» — это
:class:`~rpformatter.features.settings.ui.settings_manager.manager_widget.SettingsManagerWidget`,
у неё свой протокол сохранения (через :meth:`try_save`), поэтому она
обрабатывается отдельно.

Диалог ничего не сохраняет сам — только собирает данные из вкладок и
передаёт их в стор. Сохранение сеттингов делегируется виджету-вкладке,
который пишет файл сам.

**Сигнал :attr:`prompt_builder_requested`** пробрасывается из
:class:`SettingsManagerWidget` без изменений. Это зеркальный проброс
относительно :class:`~rpformatter.features.settings.ui.dialogs.settings_manager_dialog.SettingsManagerDialog`:
главное окно подписывается на оба диалога одним и тем же обработчиком
и не думает о том, откуда пришёл запрос.
"""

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

from rpformatter.app.theme import APP_PREFERENCES_DIALOG_QSS, apply_panel_ui_fonts
from rpformatter.core.stores.app_preferences_store import AppPreferences, AppPreferencesStore
from rpformatter.features.settings.ui.preferences import (
    AppearanceTab,
    DeepSeekTab,
    EditorTab,
    ShortcutsTab,
    SoundTab,
    TypographyTab,
)
from rpformatter.features.settings.ui.settings_manager.manager_widget import SettingsManagerWidget


class AppPreferencesDialog(QDialog):
    """Единая панель настроек приложения.

    Три сигнала уходят наружу и покрывают три разные ситуации:

    - :attr:`preferences_saved` — сохранены настройки приложения
      (шрифты, звук, типографика, DeepSeek).
    - :attr:`settings_saved` — сохранены сеттинги (лорбук, чаты,
      warning). Главное окно по этому сигналу перечитывает файл
      с диска.
    - :attr:`setting_activated` — пользователь выбрал другой сеттинг
      в списке слева. Это не то же самое, что сохранение: иногда
      достаточно переключить активный сеттинг, чтобы приложение
      обновило контекст.
    - :attr:`prompt_builder_requested` — пользователь создал новый
      сеттинг и хочет собрать для него промпт.

    Диалог не хранит изменений до сохранения: если пользователь
    закроет окно без нажатия «Сохранить», все правки отбрасываются
    вместе с инстансом диалога.
    """

    preferences_saved = Signal(object)
    """Настройки приложения сохранены. Аргумент — снимок
    :class:`~rpformatter.core.stores.app_preferences_store.AppPreferences`."""

    settings_saved = Signal()
    """Сеттинги сохранены. Аргумент не передаётся — слушатель сам
    перечитает файл с диска (см.
    :meth:`~rpformatter.app.window.RPFormatterWindow._reload_settings_from_disk`)."""

    setting_activated = Signal(str)
    """Активирован другой сеттинг. Аргумент — название."""

    prompt_builder_requested = Signal(str)
    """Запрошено создание промпта для нового сеттинга.

    Аргумент — ``entry_id`` только что созданного сеттинга.
    Пробрасывается из
    :attr:`~rpformatter.features.settings.ui.settings_manager.manager_widget.SettingsManagerWidget.prompt_builder_requested`
    без изменений.
    """

    def __init__(
            self,
            store: AppPreferencesStore,
            initial_prompt_key: str,
            parent: QWidget | None = None,
    ) -> None:
        """Создаёт диалог и загружает в него текущие настройки.

        Args:
            store: Хранилище настроек приложения. Используется для
                чтения текущего снимка и для записи при сохранении.
            initial_prompt_key: Название активного сеттинга на момент
                открытия — чтобы вкладка «Сеттинги» сразу показала
                нужную запись.
            parent: Родительский виджет.
        """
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
        """Разворачивает диалог на весь доступный экран.

        Панель настроек содержит много полей, поэтому экономить место
        не нужно. Использует экран, на котором открывается диалог,
        а не первичный — на multi-monitor системах это важно.
        """
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            self.resize(1200, 720)
            return
        geo = screen.availableGeometry()
        self.resize(geo.width(), geo.height())

    def _build_ui(self) -> None:
        """Создаёт все вкладки и подвал с кнопками.

        Вкладки настроек приложения оборачиваются в
        :class:`~PySide6.QtWidgets.QScrollArea`, чтобы их длинное
        содержимое прокручивалось. Вкладка «Сеттинги» вставляется
        без прокрутки — у неё своя внутренняя структура с
        собственными скроллами.
        """
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        title = QLabel("Настройки")
        title.setObjectName("DialogTitle")
        root.addWidget(title)

        self._tabs_widget = QTabWidget()
        self._tabs_widget.setDocumentMode(False)
        root.addWidget(self._tabs_widget, stretch=1)

        self._settings_widget = SettingsManagerWidget(
            embedded=True, initial_prompt_key=self._initial_prompt_key
        )
        self._settings_widget.saved.connect(self.settings_saved.emit)
        self._settings_widget.current_setting_changed.connect(self.setting_activated.emit)
        self._settings_widget.prompt_builder_requested.connect(
            self.prompt_builder_requested.emit
        )
        self._tabs_widget.addTab(self._settings_widget, "Сеттинги")

        self._add_prefs_tab("Внешний вид", AppearanceTab())
        self._add_prefs_tab("Звук", SoundTab())
        self._add_prefs_tab("Редактор", EditorTab())
        self._add_prefs_tab("Типографика", TypographyTab())
        self._add_prefs_tab("DeepSeek", DeepSeekTab())
        self._add_prefs_tab("Горячие клавиши", ShortcutsTab())

        root.addLayout(self._build_footer())

    def _add_prefs_tab(self, title: str, tab: QWidget) -> None:
        """Добавляет вкладку настроек приложения и подключает её сигналы.

        Контракт вкладки опциональный: если у виджета есть метод
        ``load_from`` — он сохраняется в :attr:`_tabs` для загрузки
        настроек при старте. Если есть сигнал ``changed`` — он
        подключается к :meth:`_mark_prefs_dirty`, чтобы диалог знал,
        что пользователь что-то менял.

        Args:
            title: Название вкладки в заголовке QTabWidget.
            tab: Виджет вкладки.
        """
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
        """Создаёт подвал с тремя кнопками.

        Порядок слева направо: «Сбросить настройки приложения» →
        растяжка → «Отмена» → «Сохранить». Кнопка сброса стоит
        отдельно, потому что это деструктивное действие — она не
        должна оказаться под курсором случайно.

        Returns:
            Готовый layout с кнопками.
        """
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
        """Загружает настройки во все вкладки.

        Вызывается при старте и после сброса к значениям по умолчанию.
        Флаг ``_prefs_dirty`` сбрасывается в конце — иначе диалог
        сразу считал бы себя «грязным» ещё до действий пользователя.
        """
        for widget, _ in self._tabs:
            widget.load_from(self._working)  # type: ignore[attr-defined]
        self._prefs_dirty = False

    def _collect_prefs_from_form(self) -> AppPreferences:
        """Собирает настройки из всех вкладок в один снимок.

        Каждая вкладка пишет свои поля в общий словарь через
        :meth:`collect_into`, потом словарь превращается в
        :class:`~rpformatter.core.stores.app_preferences_store.AppPreferences`.
        Метод :meth:`clamp` нормализует значения перед возвратом.

        Returns:
            Готовый снимок настроек.
        """
        data: dict = {}
        for widget, _ in self._tabs:
            widget.collect_into(data)  # type: ignore[attr-defined]
        return AppPreferences(**data).clamp()

    # ---------------------------------------------------------- dirty

    def _mark_prefs_dirty(self) -> None:
        """Помечает настройки приложения как изменённые.

        Вызывается сигналом ``changed`` от вкладок при любом изменении
        поля. Служит индикатором для :meth:`_confirm_close_if_dirty`:
        если пользователь изменил что-то и не сохранил, закрытие
        диалога требует подтверждения.
        """
        self._prefs_dirty = True

    # ---------------------------------------------------------- действия

    def _on_reset(self) -> None:
        """Сбрасывает настройки приложения к значениям по умолчанию.

        Сеттинги (лорбук, чаты, warning) не трогаются — о чём диалог
        явно предупреждает пользователя. Сброс идёт только в памяти
        диалога: чтобы он вступил в силу, нужно ещё нажать «Сохранить».
        """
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
        """Сохраняет настройки и сеттинги, закрывает диалог.

        Порядок важен: сначала сохраняются сеттинги (через
        :meth:`SettingsManagerWidget.try_save`), потому что если там
        ошибка валидации — диалог не должен закрыться, а настройки
        приложения не должны записаться. Только после успеха
        сеттингов сохраняется снимок настроек.

        Если вкладка «Сеттинги» не «грязная», она не сохраняется —
        лишняя запись файла без изменений не нужна.
        """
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
        """Отменяет изменения и закрывает диалог.

        Если есть несохранённые правки — сначала спрашивает
        подтверждение через :meth:`_confirm_close_if_dirty`.
        """
        if self._confirm_close_if_dirty():
            self.reject()

    def _confirm_close_if_dirty(self) -> bool:
        """Спрашивает подтверждение, если есть несохранённые правки.

        Учитывает два независимых флага:

        - ``_prefs_dirty`` — настройки приложения менялись.
        - :meth:`SettingsManagerWidget.is_dirty` — сеттинги менялись.

        Если хоть один поднят, диалог спрашивает пользователя. Иначе
        закрытие проходит без вопросов.

        Returns:
            ``True``, если можно закрывать; ``False``, если пользователь
            отказался.
        """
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
        """Перехватывает закрытие окна (например, клик по крестику).

        Симметричен :meth:`_on_cancel`: если есть несохранённые
        правки — спрашивает подтверждение. Отказ отменяет закрытие.

        Args:
            event: Событие закрытия Qt.
        """
        if not self._confirm_close_if_dirty():
            event.ignore()
            return
        super().closeEvent(event)
