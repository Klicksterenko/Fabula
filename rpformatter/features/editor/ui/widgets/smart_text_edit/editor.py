"""Виджет редактора RP-текста.

:class:`SmartTextEdit` — это :class:`~PySide6.QtWidgets.QTextEdit` со
встроенными возможностями:

- **Автопары.** ``(``, ``"`` и ``*`` автоматически вставляются парами,
  курсор встаёт между ними. Backspace на пустой паре удаляет оба
  символа одним нажатием.
- **Звук нажатий.** Воспроизведение короткого WAV-файла на каждый
  ввод, вставку, удаление. Громкость и файл настраиваются.
- **Проверка грамматики.** Через
  :class:`~rpformatter.features.editor.services.language_checker.LanguageCheckerManager`
  в фоновом потоке. Запускается автоматически через секунду после
  остановки ввода.
- **Подсветка.** Три типа: совпадения поиска, ошибки орфографии,
  ошибки языка. Строится модулем
  :mod:`~rpformatter.features.editor.ui.widgets.smart_text_edit.highlights`.
- **Оверлей размера шрифта.** Плавающая плашка, показывается при
  :kbd:`Ctrl+Wheel`.
- **Контекстное меню с подсказками.** Подменю «Исправить на» для
  слов с ошибками.

Виджет — самодостаточный: всё, что ему нужно, лежит в этом же пакете
или в соседних сервисах. Снаружи нужен только метод настройки шрифта
и звука — они вызываются из
:class:`~rpformatter.features.editor.ui.tabs.tab_manager.TabManager`.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QTextCursor, QTextDocumentFragment, QTextBlockFormat
from PySide6.QtWidgets import QTextEdit

from rpformatter.features.editor.domain import autopairs
from rpformatter.features.editor.services.language_checker import LanguageCheckerManager
from . import context_menu, highlights
from .font_overlay import FontSizeOverlay
from .typing_sound import TypingSoundManager


class SmartTextEdit(QTextEdit):
    """QTextEdit с языковой проверкой, звуком, оверлеем шрифта и подсветкой.

    Редактор активно использует сигналы Qt: изменения текста
    перезапускают таймер проверки, ресайз перестраивает оверлей,
    пользовательские события (клавиатура, мышь) перехватываются для
    автопар и управления шрифтом.

    Все вспомогательные сущности — оверлей, звук, менеджер проверки —
    создаются в конструкторе и живут вместе с редактором. Их
    уничтожает Qt при удалении виджета.
    """

    font_size_changed = Signal(int)
    """Размер шрифта изменился через :kbd:`Ctrl+Wheel`.

    Аргумент — новый размер в пунктах. Сигнал слушают
    :class:`~rpformatter.features.editor.ui.tabs.tab_manager.TabManager`
    и главное окно, чтобы синхронизировать размер во всех вкладках
    и сохранить его в настройках.
    """

    _FONT_MIN_PT = 10
    """Минимальный размер шрифта, до которого можно уменьшить."""
    _FONT_MAX_PT = 48
    """Максимальный размер шрифта, до которого можно увеличить."""

    def __init__(self, parent=None):
        """Создаёт редактор со всеми вложенными подсистемами.

        Args:
            parent: Родительский виджет. Обычно вкладка
                :class:`~PySide6.QtWidgets.QTabWidget`.
        """
        super().__init__(parent)
        self._find_ranges: list[tuple[int, int]] = []
        self._find_current_index = -1
        self._spell_errors: list = []
        self._language_errors: list = []

        self._font_overlay = FontSizeOverlay(self)
        self._typing_sound = TypingSoundManager(self)

        self._language_checker = LanguageCheckerManager(self)
        self._language_checker.errors_ready.connect(self._on_language_errors)

    def setPlainText(self, text: str) -> None:
        """Переопределяем, чтобы применять интервал после загрузки текста."""
        super().setPlainText(text)
        self._set_line_spacing(.9)

    def _set_line_spacing(self, factor: float = 1.5):
        """Устанавливает межстрочный интервал для всего документа."""
        block_format = QTextBlockFormat()

        # Исправление: первый аргумент должен быть float, второй — int
        block_format.setLineHeight(
            float(factor * 100),
            1
        )

        cursor = self.textCursor()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.mergeBlockFormat(block_format)
        cursor.clearSelection()
        self.setTextCursor(cursor)

    # -------------------- звук

    def set_typing_sound_enabled(self, enabled: bool) -> None:
        """Включает или выключает звук нажатий.

        Args:
            enabled: ``True``, чтобы звук играл.
        """
        self._typing_sound.set_enabled(enabled)

    def is_typing_sound_enabled(self) -> bool:
        """Возвращает ``True``, если звук включён."""
        return self._typing_sound.is_enabled()

    def set_typing_sound_file(self, path: str) -> None:
        """Меняет звуковой файл.

        Args:
            path: Путь к WAV-файлу. Если файла нет — источник не
                меняется, продолжает играть прежний звук.
        """
        self._typing_sound.set_file(path)

    def set_typing_sound_volume(self, volume: float) -> None:
        """Устанавливает громкость звука.

        Args:
            volume: Значение от 0.0 до 1.0. Обрезается до диапазона.
        """
        self._typing_sound.set_volume(volume)

    # -------------------- подсветка

    def set_find_highlights(self, ranges: list[tuple[int, int]], current_index: int = -1) -> None:
        """Устанавливает подсветку для совпадений поиска.

        Вызывается панелью поиска при каждом обновлении результатов.

        Args:
            ranges: Диапазоны совпадений.
            current_index: Индекс текущего совпадения. ``-1``, если
                ни одно не выбрано.
        """
        self._find_ranges = ranges
        self._find_current_index = current_index
        self._refresh_highlights()

    def clear_find_highlights(self) -> None:
        """Убирает подсветку поиска.

        Ошибки орфографии и языка остаются подсвеченными.
        """
        self._find_ranges = []
        self._find_current_index = -1
        self._refresh_highlights()

    def set_spell_errors(self, errors: list) -> None:
        """Устанавливает список ошибок орфографии.

        Источник ошибок — внешний спелчекер. Сам редактор его не
        запускает, только отображает.

        Args:
            errors: Список в формате ``(start, end, word, suggestions)``.
        """
        self._spell_errors = errors
        self._refresh_highlights()

    # -------------------- языковая проверка

    def _on_typing_pause(self) -> None:
        """Запускает проверку грамматики после паузы в наборе.

        Вызывается таймером ``_typing_timer``. Полный текст документа
        отправляется в
        :class:`~rpformatter.features.editor.services.language_checker.LanguageCheckerManager`.
        """
        self._language_checker.schedule_check(self.toPlainText())

    def _on_language_errors(self, errors: list) -> None:
        """Принимает результаты проверки и обновляет подсветку.

        Args:
            errors: Список ошибок от LanguageTool.
        """
        self._language_errors = errors
        self._refresh_highlights()

    def _refresh_highlights(self) -> None:
        """Перестраивает все подсветки разом.

        Вызывается после любого изменения списка ошибок или диапазонов
        поиска. Единый вход — чтобы не забыть применить изменения при
        обновлении одной из категорий.
        """
        self.setExtraSelections(
            highlights.build_extra_selections(
                self,
                find_ranges=self._find_ranges,
                find_current_index=self._find_current_index,
                spell_errors=self._spell_errors,
                language_errors=self._language_errors,
            )
        )

    # -------------------- контекстное меню

    def contextMenuEvent(self, event) -> None:
        """Показывает контекстное меню с подсказками.

        Сначала определяется слово под курсором, потом создаётся
        стандартное меню Qt, потом в него добавляются пункты
        «Исправить на» из
        :func:`~rpformatter.features.editor.ui.widgets.smart_text_edit.context_menu.build_error_menu`.

        Args:
            event: Событие контекстного меню.
        """
        cursor = self.cursorForPosition(event.pos())
        cursor.select(QTextCursor.SelectionType.WordUnderCursor)
        word_start = cursor.selectionStart()
        word_end = cursor.selectionEnd()

        menu = self.createStandardContextMenu()
        context_menu.build_error_menu(
            self,
            menu,
            word_start,
            word_end,
            spell_errors=self._spell_errors,
            language_errors=self._language_errors,
            on_apply=lambda replacement: self._replace_word(word_start, word_end, replacement),
        )
        menu.exec(event.globalPos())

    def _replace_word(self, start: int, end: int, replacement: str) -> None:
        """Заменяет диапазон текста на выбранную пользователем строку.

        Вызывается из контекстного меню при выборе варианта замены.

        Args:
            start: Начало диапазона.
            end: Конец диапазона.
            replacement: Строка-замена.
        """
        cursor = self.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(replacement)

    # -------------------- вставка без форматирования

    def insertFromMimeData(self, source) -> None:
        """Вставляет данные из буфера обмена без форматирования.

        Если данные содержат HTML (например, при копировании со
        страницы браузера), теги отбрасываются — вставляется только
        чистый текст. Это нужно, чтобы в редакторе не появлялись
        чужие шрифты и цвета.

        После вставки проигрывается звук — как за одно нажатие.

        Args:
            source: Источник данных (:class:`QMimeData`).
        """
        if source.hasText():
            self.insertPlainText(source.text())
            self._typing_sound.play()
            return
        if source.hasHtml():
            self.insertPlainText(QTextDocumentFragment.fromHtml(source.html()).toPlainText())
            self._typing_sound.play()
            return
        super().insertFromMimeData(source)

    # -------------------- размер шрифта

    def resizeEvent(self, event) -> None:
        """Перепозиционирует оверлей при изменении размера окна.

        Args:
            event: Событие изменения размера.
        """
        super().resizeEvent(event)
        self._font_overlay.reposition()

    def _apply_font_point_size(self, new_size: int) -> None:
        """Устанавливает новый размер шрифта редактора.

        Обновляет шрифт, показывает оверлей и эмитит
        :attr:`font_size_changed` — чтобы синхронизировать размер в
        других вкладках.

        Args:
            new_size: Новый размер в пунктах.
        """
        font = self.font()
        font.setPointSize(new_size)
        self.setFont(font)
        self._font_overlay.show_size(new_size)
        self.font_size_changed.emit(new_size)

    def wheelEvent(self, event) -> None:
        """Обрабатывает прокрутку и :kbd:`Ctrl+Wheel` для смены шрифта.

        Без модификатора — обычная прокрутка. С :kbd:`Ctrl` —
        изменение размера шрифта на 1 пункт вверх или вниз, ограничено
        диапазоном ``[_FONT_MIN_PT, _FONT_MAX_PT]``.

        Args:
            event: Событие колеса мыши.
        """
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta == 0:
                event.accept()
                return
            step = 1 if delta > 0 else -1
            current = self.font().pointSize() or 15
            new_size = max(self._FONT_MIN_PT, min(self._FONT_MAX_PT, current + step))
            if new_size != current:
                self._apply_font_point_size(new_size)
            event.accept()
            return
        super().wheelEvent(event)

    # -------------------- автопары

    def keyPressEvent(self, event) -> None:
        """Обрабатывает нажатия клавиш с поддержкой автопар и звука.

        Порядок обработки:

        1. Открывающий символ из пар ``(``, ``"``, ``*`` — вставка
           пары с учётом выделения.
        2. Backspace на пустой паре — удаление обоих символов.
        3. Иначе — стандартная обработка Qt.
        4. Звук — для любого значимого нажатия.

        Args:
            event: Событие нажатия клавиши.
        """
        cursor = self.textCursor()
        selection = cursor.selectedText() if cursor.hasSelection() else None

        pair_insert = autopairs.handle_pair_insert(event.text(), selection)
        if pair_insert is not None:
            self._apply_pair_insert(pair_insert)
            self._typing_sound.play()
            return

        if event.key() == Qt.Key.Key_Backspace and autopairs.should_delete_pair(
                self.toPlainText(), cursor.position()
        ):
            self._apply_pair_delete()
            self._typing_sound.play()
            return

        super().keyPressEvent(event)

        if event.text() or event.key() in (
                Qt.Key.Key_Enter,
                Qt.Key.Key_Return,
                Qt.Key.Key_Delete,
        ):
            self._typing_sound.play()

    def _apply_pair_insert(self, insert: autopairs.PairInsert) -> None:
        """Применяет вставку пары символов к документу.

        Смещение курсора — от позиции до вставки, поэтому после
        ``insertText`` позиция корректируется: ``insert.cursor_offset``
        отсчитывается от исходной позиции.

        Args:
            insert: Описание вставки из домена.
        """
        cursor = self.textCursor()
        cursor.beginEditBlock()
        base_pos = cursor.position()
        cursor.insertText(insert.text)
        if insert.cursor_offset:
            cursor.setPosition(base_pos + insert.cursor_offset)
        cursor.endEditBlock()
        self.setTextCursor(cursor)

    def _apply_pair_delete(self) -> None:
        """Удаляет пару символов вокруг курсора.

        Удаление обёрнуто в :meth:`beginEditBlock`, чтобы Qt
        воспринимал его как одну операцию — тогда отмена через
        :kbd:`Ctrl+Z` вернёт оба символа сразу.
        """
        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.deletePreviousChar()
        cursor.deleteChar()
        cursor.endEditBlock()
        self.setTextCursor(cursor)
