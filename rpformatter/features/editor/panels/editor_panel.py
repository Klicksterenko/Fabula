"""Панель редактора: заголовок, выбор сеттинга и OutputEditor.

:class:`EditorPanel` — это обёртка над
:class:`~rpformatter.features.editor.ui.widgets.output_editor.OutputEditor`,
которая добавляет сверху две вещи:

- Заголовок «Редактор» с кнопкой настроек приложения.
- Выпадающий список активных сеттингов.

Сам редактор (вкладки, тулбар, поиск, попапы) живёт внутри
:class:`~rpformatter.features.editor.ui.widgets.output_editor.OutputEditor`
и не знает о существовании этой панели. Панель — тонкий слой,
который просто связывает выбор сеттинга с колбэком главного окна.
"""

from __future__ import annotations

import qtawesome as qta
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme import (
    EDITOR_QSS,
    apply_panel_ui_fonts,
)
from rpformatter.features.editor.ui.popups.settings_popup import SettingsManagerDialog
from rpformatter.features.editor.ui.widgets.output_editor import OutputEditor


class EditorPanel(QWidget):
    """Панель редактора с заголовком, выбором промпта и :class:`OutputEditor`.

    Панель не хранит состояние сеттинга — только текущее выбранное
    значение в комбобоксе и ссылку на колбэк. Смена сеттинга идёт
    через ``on_prompt_changed_callback``, который прокидывает главное
    окно. Так панель не знает, что происходит с другими фичами при
    переключении (смена вкладок, навигация DeepSeek, синхронизация
    лорбука) — этим занимается :class:`~rpformatter.app.window.RPFormatterWindow`.
    """

    def __init__(
            self,
            output_editor: OutputEditor,
            settings_titles: list,
            current_prompt_key: str,
            on_prompt_changed_callback,
            on_manage_settings_callback=None,
            parent=None,
    ):
        """Собирает панель и подписывается на события комбобокса.

        Args:
            output_editor: Готовый редактор, уже настроенный снаружи.
                Панель не создаёт его, только встраивает.
            settings_titles: Список названий сеттингов для комбобокса.
            current_prompt_key: Активный сеттинг на момент создания.
                Если он есть в ``settings_titles``, комбобокс сразу
                встанет на него.
            on_prompt_changed_callback: Функция ``callback(new_key: str)``,
                которая вызывается при смене сеттинга пользователем.
                Панель только эмитит намерение, вся логика переключения
                — на стороне окна.
            on_manage_settings_callback: Функция без аргументов для
                кнопки-шестерёнки. Если ``None``, кнопка отключается —
                это позволяет использовать панель без настроек,
                например в тестах.
            parent: Родительский виджет.
        """
        super().__init__(parent)

        self.output_editor = output_editor
        self.settings_titles = settings_titles
        self.current_prompt_key = current_prompt_key
        self.on_prompt_changed_callback = on_prompt_changed_callback
        self.on_manage_settings_callback = on_manage_settings_callback

        self.setObjectName("rp_main_panel")
        self.setStyleSheet(EDITOR_QSS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)

        lbl_editor = QLabel("Редактор")
        lbl_editor.setObjectName("rp_editor_title")
        lbl_editor.setStyleSheet(EDITOR_QSS)
        header_row.addWidget(lbl_editor)
        header_row.addStretch(1)

        self.manage_settings_btn = QPushButton()
        self.manage_settings_btn.setIcon(qta.icon("fa5s.cog", color="#d4d4d4"))
        self.manage_settings_btn.setIconSize(QSize(16, 16))
        self.manage_settings_btn.setToolTip("Настройки приложения")
        self.manage_settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.manage_settings_btn.setFixedSize(34, 30)
        if on_manage_settings_callback:
            self.manage_settings_btn.clicked.connect(on_manage_settings_callback)
        else:
            self.manage_settings_btn.setEnabled(False)
        header_row.addWidget(self.manage_settings_btn)

        layout.addLayout(header_row)

        prompt_row = QHBoxLayout()
        prompt_row.setSpacing(8)

        self.prompt_btn = QPushButton()
        self.prompt_btn.setObjectName("rp_prompt_button")
        self.prompt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prompt_btn.setText(f"📚 {current_prompt_key}")
        self.prompt_btn.clicked.connect(self._open_settings_popup)
        prompt_row.addWidget(self.prompt_btn, stretch=1)

        self._settings_manager = SettingsManagerDialog(self)
        self._settings_manager.setting_selected.connect(self._on_prompt_changed)
        self._settings_titles = settings_titles

        layout.addLayout(prompt_row)

        layout.addWidget(self.output_editor, stretch=1)
        apply_panel_ui_fonts(self)

    def _open_settings_popup(self):
        """Открывает большой диалог менеджера."""
        # Передаем актуальный список сеттингов и текущий выбранный ключ
        self._settings_manager.load_and_populate(self._settings_titles, self.current_prompt_key)

        # Показываем по центру главного окна
        self._settings_manager.show()
        self._settings_manager.raise_()
        self._settings_manager.activateWindow()

    def _on_prompt_changed(self, new_key: str):
        """Обрабатывает выбор сеттинга пользователем.

        Пропускает событие, если ключ не входит в актуальный список
        (защита от рассинхронизации при обновлении списка) или если
        колбэк не задан. Иначе обновляет локальный ключ и вызывает
        колбэк — дальше дело главного окна.

        Args:
            new_key: Название сеттинга, выбранное в комбобоксе.
        """
        if new_key in self._settings_titles and self.on_prompt_changed_callback:
            self.current_prompt_key = new_key
            self.prompt_btn.setText(f"📚 {new_key}")
            self.on_prompt_changed_callback(new_key)

    def set_current_prompt(self, key: str):
        """Меняет активный сеттинг программно, без эмита сигнала.

        Используется, когда сеттинг выбирается не в этой панели,
        а, например, в диалоге настроек. Сигнал не эмитится:
        колбэк вызывать не нужно, потому что переключение уже
        произошло из другого источника.

        Args:
            key: Название сеттинга. Если его нет в списке — ничего
                не делается.
        """
        if key in self._settings_titles:
            self.current_prompt_key = key
            self.prompt_btn.setText(f"📚 {key}")

    def refresh_settings_titles(self, settings_titles: list, *, select_key: str | None = None) -> None:
        """Обновляет список сеттингов в комбобоксе.

        Вызывается после сохранения настроек, когда список сеттингов
        мог измениться (добавлены, удалены, переименованы).

        Логика выбора активного элемента:

        1. Если передан ``select_key`` и он есть в новом списке —
           выбирается он.
        2. Иначе — текущий выбранный, если он остался в списке.
        3. Иначе — первый из нового списка.

        Сигнал ``currentTextChanged`` блокируется: обновление списка —
        это не выбор пользователя, эмитить ``on_prompt_changed_callback``
        не нужно.

        Args:
            settings_titles: Новый список названий сеттингов.
            select_key: Если передан — этот ключ станет активным
                (при условии, что он есть в списке).
        """
        self._settings_titles = settings_titles
        current = select_key or self.current_prompt_key

        if current in settings_titles:
            self.set_current_prompt(current)
        elif settings_titles:
            self.set_current_prompt(settings_titles[0])
