from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QTextCursor, QTextDocumentFragment
from PySide6.QtWidgets import QTextEdit

from rpformatter.features.editor.domain import autopairs
from rpformatter.features.editor.services.language_checker import LanguageCheckerManager
from . import context_menu, highlights
from .font_overlay import FontSizeOverlay
from .typing_sound import TypingSoundManager


class SmartTextEdit(QTextEdit):
    """QTextEdit с языковой проверкой, звуком, оверлеем шрифта и подсветкой."""

    font_size_changed = Signal(int)

    _FONT_MIN_PT = 10
    _FONT_MAX_PT = 48
    _LANG_CHECK_DELAY_MS = 1000

    def __init__(self, parent=None):
        super().__init__(parent)
        self._find_ranges: list[tuple[int, int]] = []
        self._find_current_index = -1
        self._spell_errors: list = []
        self._language_errors: list = []

        self._font_overlay = FontSizeOverlay(self)
        self._typing_sound = TypingSoundManager(self)

        self._language_checker = LanguageCheckerManager(self)
        self._language_checker.errors_ready.connect(self._on_language_errors)

        self._typing_timer = QTimer(self)
        self._typing_timer.setSingleShot(True)
        self._typing_timer.setInterval(self._LANG_CHECK_DELAY_MS)
        self._typing_timer.timeout.connect(self._on_typing_pause)

        self.textChanged.connect(self._typing_timer.start)

    # -------------------- звук

    def set_typing_sound_enabled(self, enabled: bool) -> None:
        self._typing_sound.set_enabled(enabled)

    def is_typing_sound_enabled(self) -> bool:
        return self._typing_sound.is_enabled()

    def set_typing_sound_file(self, path: str) -> None:
        self._typing_sound.set_file(path)

    def set_typing_sound_volume(self, volume: float) -> None:
        self._typing_sound.set_volume(volume)

    # -------------------- подсветка

    def set_find_highlights(self, ranges: list[tuple[int, int]], current_index: int = -1) -> None:
        self._find_ranges = ranges
        self._find_current_index = current_index
        self._refresh_highlights()

    def clear_find_highlights(self) -> None:
        self._find_ranges = []
        self._find_current_index = -1
        self._refresh_highlights()

    def set_spell_errors(self, errors: list) -> None:
        self._spell_errors = errors
        self._refresh_highlights()

    # -------------------- языковая проверка

    def _on_typing_pause(self) -> None:
        self._language_checker.schedule_check(self.toPlainText())

    def _on_language_errors(self, errors: list) -> None:
        self._language_errors = errors
        self._refresh_highlights()

    def _refresh_highlights(self) -> None:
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
        cursor = self.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(replacement)

    # -------------------- вставка без форматирования

    def insertFromMimeData(self, source) -> None:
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
        super().resizeEvent(event)
        self._font_overlay.reposition()

    def _apply_font_point_size(self, new_size: int) -> None:
        font = self.font()
        font.setPointSize(new_size)
        self.setFont(font)
        self._font_overlay.show_size(new_size)
        self.font_size_changed.emit(new_size)

    def wheelEvent(self, event) -> None:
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
        cursor = self.textCursor()
        cursor.beginEditBlock()
        base_pos = cursor.position()
        cursor.insertText(insert.text)
        if insert.cursor_offset:
            cursor.setPosition(base_pos + insert.cursor_offset)
        cursor.endEditBlock()
        self.setTextCursor(cursor)

    def _apply_pair_delete(self) -> None:
        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.deletePreviousChar()
        cursor.deleteChar()
        cursor.endEditBlock()
        self.setTextCursor(cursor)
