import os

from PySide6.QtCore import Qt, QTimer, QUrl, Signal, QPropertyAnimation, QEasingCurve, QPoint
from PySide6.QtGui import QTextDocumentFragment, QTextCursor, QAction, QTextCharFormat, QColor
from PySide6.QtMultimedia import QSoundEffect  # Импортируем QSoundEffect
from PySide6.QtWidgets import QLabel, QTextEdit

from rpformatter.gui.widgets.language_check import LanguageCheckerManager
from rpformatter.gui.widgets.spell_check import SpellCheckerManager


class SmartTextEdit(QTextEdit):
    font_size_changed = Signal(int)

    _FONT_MIN_PT = 10
    _FONT_MAX_PT = 48

    def __init__(self, parent=None):
        super().__init__(parent)
        self._find_ranges: list[tuple[int, int]] = []
        self._find_current_index = -1

        self._font_overlay = QLabel(self)
        self._font_overlay.setObjectName("rp_font_size_overlay")
        self._font_overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._font_overlay.setStyleSheet(
            "background-color: rgba(20, 20, 20, 210);"
            "color: #f5f5f5;"
            "border: 1px solid #333333;"
            "border-radius: 8px;"
            "padding: 8px 16px;"
            "font-size: 14px;"
            "font-weight: 600;"
        )
        self._font_overlay.hide()
        self._font_overlay_timer = QTimer(self)
        self._font_overlay_timer.setSingleShot(True)
        self._font_overlay_timer.setInterval(900)
        self._font_overlay_timer.timeout.connect(self._font_overlay.hide)
        self._font_fade = QPropertyAnimation(self._font_overlay, b"windowOpacity", self)
        self._font_fade.setDuration(180)
        self._font_fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._spell_checker = SpellCheckerManager(self)
        self._spell_checker.errors_ready.connect(self._apply_spell_highlights)

        self._language_checker = LanguageCheckerManager(self)
        self._language_checker.errors_ready.connect(self._apply_language_highlights)

        self._pending_check_text = ""
        self._last_errors = []
        self._last_language_errors = []

        self._typing_timer = QTimer(self)
        self._typing_timer.setSingleShot(True)
        self._typing_timer.setInterval(1000)
        self._typing_timer.timeout.connect(self._on_typing_pause)

        self.textChanged.connect(self._on_text_changed)

        # --- НАСТРОЙКА ЗВУКА (обновлено) ---
        self._typing_sound_enabled = True
        # Инициализируем QSoundEffect один раз
        self._sound_effect = QSoundEffect(self)
        # Укажите путь к вашему .wav файлу
        sound_file_path = "public/sounds/key_pressed.wav"
        if os.path.exists(sound_file_path):
            self._sound_effect.setSource(QUrl.fromLocalFile(sound_file_path))
        else:
            # Можно добавить логирование, что файл не найден
            print(f"Sound file not found: {sound_file_path}")

        # Настройка громкости (от 0.0 до 1.0)
        self._sound_effect.setVolume(0.5)

    # ---------- PUBLIC API для управления звуком ----------
    def set_typing_sound_enabled(self, enabled: bool):
        """Включить/выключить звук печати."""
        self._typing_sound_enabled = enabled

    def is_typing_sound_enabled(self) -> bool:
        return self._typing_sound_enabled

    def set_typing_sound_file(self, file_path: str):
        """Сменить звуковой файл (должен быть .wav)."""
        if os.path.exists(file_path):
            self._sound_effect.setSource(QUrl.fromLocalFile(file_path))
        else:
            print(f"Sound file not found: {file_path}")

    def set_typing_sound_volume(self, volume: float):
        """Установить громкость звука (0.0 - 1.0)."""
        self._sound_effect.setVolume(max(0.0, min(1.0, volume)))

    # ---------- Воспроизведение звука ----------
    def _play_typing_sound(self):
        """Проигрывает звук, прерывая предыдущий, если он ещё звучит."""
        if self._typing_sound_enabled and self._sound_effect.isLoaded():
            self._sound_effect.stop()
            self._sound_effect.play()

    # ---------- Существующие методы (без изменений) ----------
    def _apply_spell_highlights(self, errors):
        self._last_errors = errors
        self._apply_all_highlights()

    def _on_text_changed(self):
        self._typing_timer.start()

    def _on_typing_pause(self):
        text = self.toPlainText()
        self._spell_checker.schedule_check(text)
        self._language_checker.schedule_check(text)

    def _apply_language_highlights(self, errors):
        self._last_language_errors = errors
        self._apply_all_highlights()

    def set_find_highlights(
        self,
        ranges: list[tuple[int, int]],
        current_index: int = -1,
    ) -> None:
        self._find_ranges = ranges
        self._find_current_index = current_index
        self._apply_all_highlights()

    def clear_find_highlights(self) -> None:
        self._find_ranges = []
        self._find_current_index = -1
        self._apply_all_highlights()

    def _apply_all_highlights(self):
        extra_selections = []

        find_all_format = QTextCharFormat()
        find_all_format.setBackground(QColor(255, 193, 7, 55))
        find_all_format.setForeground(QColor(255, 248, 225))

        find_current_format = QTextCharFormat()
        find_current_format.setBackground(QColor(25, 118, 210, 170))
        find_current_format.setForeground(QColor(255, 255, 255))
        find_current_format.setFontWeight(600)
        find_current_format.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
        find_current_format.setUnderlineColor(QColor(144, 202, 249))

        for i, (start, end) in enumerate(self._find_ranges):
            selection = QTextEdit.ExtraSelection()
            selection.cursor = self.textCursor()
            selection.cursor.setPosition(start)
            selection.cursor.setPosition(end, QTextCursor.KeepAnchor)
            selection.format = find_current_format if i == self._find_current_index else find_all_format
            extra_selections.append(selection)

        red_format = QTextCharFormat()
        red_format.setUnderlineStyle(QTextCharFormat.SpellCheckUnderline)
        red_format.setUnderlineColor(QColor(255, 0, 0))

        for start, end, word, suggestions in self._last_errors:
            selection = QTextEdit.ExtraSelection()
            selection.cursor = self.textCursor()
            selection.cursor.setPosition(start)
            selection.cursor.setPosition(end, QTextCursor.KeepAnchor)
            selection.format = red_format
            extra_selections.append(selection)

        blue_format = QTextCharFormat()
        blue_format.setUnderlineStyle(QTextCharFormat.SpellCheckUnderline)
        blue_format.setUnderlineColor(QColor(100, 100, 255))

        for start, end, message, suggestions in self._last_language_errors:
            selection = QTextEdit.ExtraSelection()
            selection.cursor = self.textCursor()
            selection.cursor.setPosition(start)
            selection.cursor.setPosition(end, QTextCursor.KeepAnchor)
            selection.format = blue_format
            extra_selections.append(selection)

        self.setExtraSelections(extra_selections)

    def contextMenuEvent(self, event):
        cursor = self.cursorForPosition(event.pos())
        cursor.select(QTextCursor.WordUnderCursor)
        selected_word = cursor.selectedText()
        word_start = cursor.selectionStart()
        word_end = cursor.selectionEnd()

        menu = self.createStandardContextMenu()

        for start, end, message, suggestions in self._last_language_errors:
            if start == word_start and end == word_end:
                menu.addSeparator()
                if message:
                    info_action = QAction(message, self)
                    info_action.setEnabled(False)
                    menu.addAction(info_action)
                if suggestions:
                    suggestions_menu = menu.addMenu("Исправить на")
                    for sugg in suggestions:
                        action = QAction(sugg, self)
                        action.triggered.connect(lambda checked, s=sugg: self._replace_word(word_start, word_end, s))
                        suggestions_menu.addAction(action)
                else:
                    no_sugg = QAction("(нет вариантов)", self)
                    no_sugg.setEnabled(False)
                    menu.addAction(no_sugg)
                menu.exec_(event.globalPos())
                return

        for start, end, word, suggestions in self._last_errors:
            if start == word_start and end == word_end:
                menu.addSeparator()
                if suggestions:
                    suggestions_menu = menu.addMenu("Исправить на")
                    for sugg in suggestions:
                        action = QAction(sugg, self)
                        action.triggered.connect(lambda checked, s=sugg: self._replace_word(word_start, word_end, s))
                        suggestions_menu.addAction(action)
                else:
                    no_sugg = QAction("(нет вариантов)", self)
                    no_sugg.setEnabled(False)
                    menu.addAction(no_sugg)

                add_action = QAction(f"Добавить '{word}' в словарь", self)
                add_action.triggered.connect(lambda: self._add_word_to_dict(word))
                menu.addAction(add_action)
                menu.exec_(event.globalPos())
                return

        menu.exec_(event.globalPos())

    def _replace_word(self, start, end, new_word):
        cursor = self.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.KeepAnchor)
        cursor.insertText(new_word)

    def _add_word_to_dict(self, word):
        self._spell_checker.add_word_to_user_dict(word)
        self._on_typing_pause()

    def insertFromMimeData(self, source):
        """Вставка без форматирования + звук (один раз за вставку)."""
        if source.hasText():
            self.insertPlainText(source.text())
            self._play_typing_sound()
            return
        if source.hasHtml():
            self.insertPlainText(
                QTextDocumentFragment.fromHtml(source.html()).toPlainText()
            )
            self._play_typing_sound()
            return
        super().insertFromMimeData(source)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_font_overlay()

    def _position_font_overlay(self) -> None:
        self._font_overlay.adjustSize()
        x = (self.width() - self._font_overlay.width()) // 2
        self._font_overlay.move(QPoint(max(8, x), 14))

    def _show_font_size_overlay(self, point_size: int) -> None:
        self._font_overlay.setText(f"{point_size} pt")
        self._position_font_overlay()
        self._font_overlay.show()
        self._font_overlay.raise_()
        self._font_fade.stop()
        self._font_overlay.setWindowOpacity(1.0)
        self._font_overlay_timer.start()

    def _apply_font_point_size(self, new_size: int) -> None:
        font = self.font()
        font.setPointSize(new_size)
        self.setFont(font)
        self._show_font_size_overlay(new_size)
        self.font_size_changed.emit(new_size)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta == 0:
                event.accept()
                return
            step = 1 if delta > 0 else -1
            current_size = self.font().pointSize()
            if current_size <= 0:
                current_size = 15
            new_size = max(self._FONT_MIN_PT, min(self._FONT_MAX_PT, current_size + step))
            if new_size != current_size:
                self._apply_font_point_size(new_size)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event):
        pairs = {"(": ")", '"': '"', "*": "*"}

        text = event.text()

        # Обработка автозавершения парных скобок
        if text in pairs:
            cursor = self.textCursor()
            cursor.beginEditBlock()
            if cursor.hasSelection():
                selected = cursor.selectedText()
                cursor.insertText(text + selected + pairs[text])
            else:
                pos = cursor.position()
                cursor.insertText(text + pairs[text])
                cursor.setPosition(pos + 1)
            cursor.endEditBlock()
            self.setTextCursor(cursor)
            self._play_typing_sound()
            return

        # Обработка Backspace (удаление пары)
        if event.key() == Qt.Key_Backspace:
            cursor = self.textCursor()
            pos = cursor.position()
            plain = self.toPlainText()
            length = len(plain)

            left = plain[pos - 1] if 0 < pos <= length else ''
            right = plain[pos] if 0 <= pos < length else ''

            if left in pairs and right == pairs[left]:
                cursor.beginEditBlock()
                cursor.deletePreviousChar()
                cursor.deleteChar()
                cursor.endEditBlock()
                self.setTextCursor(cursor)
                self._play_typing_sound()
                return

            super().keyPressEvent(event)
            self._play_typing_sound()
            return

        # Для всех остальных клавиш
        super().keyPressEvent(event)

        if event.text() or event.key() in (Qt.Key_Enter, Qt.Key_Return, Qt.Key_Delete):
            self._play_typing_sound()
