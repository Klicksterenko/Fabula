"""Всплывающая панель поиска и замены для редактора RP-текста."""

from __future__ import annotations

import re
from typing import Literal, Optional

import qtawesome as qta
from PySide6.QtCore import QEvent, QPoint, QTimer, Qt, Signal, QSize
from PySide6.QtGui import QColor, QFont, QHideEvent, QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from rpformatter.app.theme import FIND_REPLACE_BAR_QSS
from rpformatter.features.editor.ui.widgets.smart_text_edit import SmartTextEdit

SearchMode = Literal["find", "replace"]
_ICON = "#c8c8c8"
_ICON_MUTED = "#8a8a8a"


def _find_ranges(
    text: str,
    query: str,
    *,
    case_sensitive: bool,
    whole_word: bool,
) -> list[tuple[int, int]]:
    if not query:
        return []

    flags = 0 if case_sensitive else re.IGNORECASE
    if whole_word:
        pattern = r"\b" + re.escape(query) + r"\b"
    else:
        pattern = re.escape(query)

    return [(m.start(), m.end()) for m in re.finditer(pattern, text, flags)]


class FindReplaceBar(QWidget):
    """Оверлей поиска в стиле VS Code: стрелка слева открывает замену."""

    closed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("rp_find_replace_bar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(FIND_REPLACE_BAR_QSS)
        self.setFixedWidth(420)
        compact = QFont("Segoe UI", 10)
        compact.setPixelSize(13)
        self.setFont(compact)

        self._editor: SmartTextEdit | None = None
        self._anchor: QWidget | None = None
        self._mode: SearchMode = "find"
        self._ranges: list[tuple[int, int]] = []
        self._current_index = -1
        self._last_query = ""

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(120)
        self._search_timer.timeout.connect(self._run_search)

        self._build_ui()
        if parent is not None:
            parent.installEventFilter(self)
        self.hide()

    def set_anchor(self, widget: QWidget | None) -> None:
        if self._anchor is not None:
            self._anchor.removeEventFilter(self)
        self._anchor = widget
        if widget is not None:
            widget.installEventFilter(self)
            tab_bar = getattr(widget, "tabBar", lambda: None)()
            if tab_bar is not None:
                tab_bar.installEventFilter(self)

    def set_editor(self, editor: SmartTextEdit | None) -> None:
        if self._editor is not None:
            try:
                self._editor.textChanged.disconnect(self._schedule_search)
            except (RuntimeError, TypeError):
                pass
        self._editor = editor
        if editor is not None:
            editor.textChanged.connect(self._schedule_search)
        if self.isVisible() and editor is not None:
            self._run_search()

    def show_find(self, initial_text: str = "") -> None:
        self._apply_query_seed(initial_text)
        self._set_replace_visible(False, focus_replace=False)
        self._present()
        self.find_edit.setFocus()
        self.find_edit.selectAll()

    def hide_bar(self) -> None:
        if not self.isVisible():
            return
        self._clear_highlights()
        self.hide()
        self.closed.emit()
        if self._editor is not None:
            self._editor.setFocus()

    def is_active(self) -> bool:
        return self.isVisible()

    @property
    def mode(self) -> SearchMode:
        return self._mode

    def hideEvent(self, event: QHideEvent) -> None:
        self._clear_highlights()
        super().hideEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide_bar()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self._mode == "replace" and self.replace_edit.hasFocus():
                self._replace_current()
            elif event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self._go_previous()
            else:
                self._go_next()
            event.accept()
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched, event: QEvent) -> bool:
        if self.isVisible() and event.type() in (
            QEvent.Type.Resize,
            QEvent.Type.Move,
            QEvent.Type.Show,
        ):
            self._reposition()
        if isinstance(watched, QLineEdit) and event.type() in (
            QEvent.Type.FocusIn,
            QEvent.Type.FocusOut,
        ):
            self._refresh_field_shells()
        return super().eventFilter(watched, event)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 8, 10)
        outer.setSpacing(0)

        container = QWidget(self)
        container.setObjectName("popup_container")
        container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        shadow = QGraphicsDropShadowEffect(container)
        shadow.setBlurRadius(22)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 4)
        container.setGraphicsEffect(shadow)

        card = QHBoxLayout(container)
        card.setContentsMargins(4, 6, 8, 6)
        card.setSpacing(4)

        self.expand_btn = self._icon_button("fa5s.chevron-right", "Показать замену")
        self.expand_btn.setObjectName("find_expand_btn")
        self.expand_btn.setFixedSize(22, 22)
        self.expand_btn.clicked.connect(self._toggle_replace)
        card.addWidget(self.expand_btn, alignment=Qt.AlignmentFlag.AlignTop)

        rows = QVBoxLayout()
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(4)

        find_row = QHBoxLayout()
        find_row.setSpacing(6)

        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("Найти")
        self.find_edit.textChanged.connect(self._schedule_search)
        self.find_edit.returnPressed.connect(self._go_next)

        self.case_btn = self._toggle_button("Aa", "Учитывать регистр")
        self.case_btn.toggled.connect(self._schedule_search)
        self.word_btn = self._toggle_button("ab", "Слово целиком")
        self.word_btn.toggled.connect(self._schedule_search)

        self._find_shell = self._input_shell(
            self.find_edit,
            extra=(self.case_btn, self.word_btn),
        )
        find_row.addWidget(self._find_shell, stretch=1)

        self.status_label = QLabel()
        self.status_label.setObjectName("find_status")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.status_label.setMinimumWidth(88)
        find_row.addWidget(self.status_label)

        self.prev_btn = self._icon_button("fa5s.chevron-up", "Предыдущее (Shift+Enter)")
        self.prev_btn.clicked.connect(self._go_previous)
        find_row.addWidget(self.prev_btn)

        self.next_btn = self._icon_button("fa5s.chevron-down", "Следующее (Enter)")
        self.next_btn.clicked.connect(self._go_next)
        find_row.addWidget(self.next_btn)

        self.close_btn = self._icon_button("fa5s.times", "Закрыть (Esc)")
        self.close_btn.setObjectName("find_close_btn")
        self.close_btn.clicked.connect(self.hide_bar)
        find_row.addWidget(self.close_btn)
        rows.addLayout(find_row)

        replace_row = QHBoxLayout()
        replace_row.setSpacing(6)

        self.replace_edit = QLineEdit()
        self.replace_edit.setPlaceholderText("Заменить")
        self.replace_edit.returnPressed.connect(self._replace_current)
        self._replace_shell = self._input_shell(self.replace_edit)
        replace_row.addWidget(self._replace_shell, stretch=1)

        spacer = QWidget()
        spacer.setMinimumWidth(88)
        spacer.setMaximumWidth(88)
        replace_row.addWidget(spacer)

        self.replace_btn = self._icon_button("fa5s.reply", "Заменить")
        self.replace_btn.clicked.connect(self._replace_current)
        replace_row.addWidget(self.replace_btn)

        self.replace_all_btn = self._icon_button("fa5s.reply-all", "Заменить все")
        self.replace_all_btn.clicked.connect(self._replace_all)
        replace_row.addWidget(self.replace_all_btn)

        close_spacer = QWidget()
        close_spacer.setFixedSize(22, 22)
        replace_row.addWidget(close_spacer)

        self._replace_row_widget = QWidget()
        self._replace_row_widget.setLayout(replace_row)
        rows.addWidget(self._replace_row_widget)

        card.addLayout(rows, stretch=1)
        outer.addWidget(container)
        self._replace_row_widget.hide()

    def _input_shell(self, edit: QLineEdit, extra: tuple[QWidget, ...] = ()) -> QWidget:
        shell = QWidget()
        shell.setObjectName("find_field_shell")
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(8, 0, 4, 0)
        layout.setSpacing(2)

        edit.setObjectName("find_inner_edit")
        edit.setFrame(False)
        edit.installEventFilter(self)
        layout.addWidget(edit, stretch=1)
        for widget in extra:
            layout.addWidget(widget)
        shell._bound_edit = edit  # noqa: SLF001
        return shell

    @staticmethod
    def _icon_button(icon_name: str, tooltip: str) -> QToolButton:
        btn = QToolButton()
        btn.setIcon(qta.icon(icon_name, color=_ICON))
        btn.setIconSize(QSize(12, 12))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setAutoRaise(True)
        btn.setFixedSize(22, 22)
        return btn

    @staticmethod
    def _toggle_button(label: str, tooltip: str) -> QToolButton:
        btn = QToolButton()
        btn.setText(label)
        btn.setCheckable(True)
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setAutoRaise(True)
        btn.setFixedSize(22, 22)
        btn.setObjectName("find_toggle_btn")
        return btn

    def _toggle_replace(self) -> None:
        opening = self._mode != "replace"
        self._set_replace_visible(opening, focus_replace=opening)
        self._present()

    def _set_replace_visible(self, visible: bool, *, focus_replace: bool) -> None:
        self._mode = "replace" if visible else "find"
        self._replace_row_widget.setVisible(visible)
        icon = "fa5s.chevron-down" if visible else "fa5s.chevron-right"
        self.expand_btn.setIcon(qta.icon(icon, color=_ICON_MUTED))
        self.expand_btn.setToolTip("Скрыть замену" if visible else "Показать замену")
        self._update_status()
        if focus_replace:
            self.replace_edit.setFocus()
            self.replace_edit.selectAll()

    def _apply_query_seed(self, initial_text: str) -> None:
        if initial_text and not self.find_edit.text():
            self.find_edit.setText(initial_text)
        elif not self.find_edit.text() and self._editor is not None:
            selected = self._selected_plain_text()
            if selected and "\n" not in selected:
                self.find_edit.setText(selected)

    def _present(self) -> None:
        self.adjustSize()
        self.show()
        self.raise_()
        self._reposition()
        self._schedule_search()

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return

        anchor = self._anchor or parent
        tab_bar = getattr(anchor, "tabBar", lambda: None)()
        origin = anchor.mapTo(parent, QPoint(0, 0)) if anchor is not parent else QPoint(0, 0)
        tab_h = tab_bar.height() if tab_bar is not None else 0
        x = origin.x() + anchor.width() - self.width() - 2
        y = origin.y() + tab_h + 2
        self.move(max(4, x), max(4, y))
        self.raise_()

    def _selected_plain_text(self) -> str:
        if self._editor is None:
            return ""
        cursor = self._editor.textCursor()
        if not cursor.hasSelection():
            return ""
        return cursor.selectedText().replace("\u2029", "\n")

    def _schedule_search(self) -> None:
        self._search_timer.start()

    def _run_search(self) -> None:
        if self._editor is None:
            return

        query = self.find_edit.text()
        text = self._editor.toPlainText()
        self._ranges = _find_ranges(
            text,
            query,
            case_sensitive=self.case_btn.isChecked(),
            whole_word=self.word_btn.isChecked(),
        )

        if not query:
            self._current_index = -1
            self._update_status()
            self._apply_highlights()
            return

        if query != self._last_query or self._current_index >= len(self._ranges):
            self._current_index = 0 if self._ranges else -1
        self._last_query = query

        self._update_status()
        self._apply_highlights()

        if self._ranges and self._current_index >= 0:
            self._scroll_to_current(select=True)

    def _update_status(self) -> None:
        query = self.find_edit.text()
        has_query = bool(query)
        count = len(self._ranges)

        if not has_query:
            self.status_label.setText("")
            self.status_label.setProperty("matchState", "")
            self._find_shell.setProperty("matchState", "")
        elif count == 0:
            self.status_label.setText("Нет совпадений")
            self.status_label.setProperty("matchState", "none")
            self._find_shell.setProperty("matchState", "none")
        else:
            current = self._current_index + 1 if self._current_index >= 0 else 0
            self.status_label.setText(f"{current} из {count}")
            self.status_label.setProperty("matchState", "found")
            self._find_shell.setProperty("matchState", "found")

        self._refresh_field_shells()
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

        nav_enabled = has_query and count > 0
        self.prev_btn.setEnabled(nav_enabled)
        self.next_btn.setEnabled(nav_enabled)
        replace_enabled = nav_enabled and self._mode == "replace"
        self.replace_btn.setEnabled(replace_enabled)
        self.replace_all_btn.setEnabled(replace_enabled)

    def _refresh_field_shells(self) -> None:
        for shell in self.findChildren(QWidget, "find_field_shell"):
            edit = getattr(shell, "_bound_edit", None)
            focused = bool(edit is not None and edit.hasFocus())
            shell.setProperty("focused", "true" if focused else "false")
            shell.style().unpolish(shell)
            shell.style().polish(shell)

    def _apply_highlights(self) -> None:
        if self._editor is None:
            return
        self._editor.set_find_highlights(self._ranges, self._current_index)

    def _clear_highlights(self) -> None:
        if self._editor is not None:
            self._editor.clear_find_highlights()

    def _go_next(self) -> None:
        if not self._ranges:
            self._run_search()
            return
        self._current_index = (self._current_index + 1) % len(self._ranges)
        self._update_status()
        self._apply_highlights()
        self._scroll_to_current(select=True)

    def _go_previous(self) -> None:
        if not self._ranges:
            self._run_search()
            return
        self._current_index = (self._current_index - 1) % len(self._ranges)
        self._update_status()
        self._apply_highlights()
        self._scroll_to_current(select=True)

    def _scroll_to_current(self, *, select: bool) -> None:
        if self._editor is None or self._current_index < 0:
            return
        start, end = self._ranges[self._current_index]
        cursor = self._editor.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self._editor.setTextCursor(cursor)
        self._editor.ensureCursorVisible()
        if not select:
            cursor.clearSelection()
            self._editor.setTextCursor(cursor)

    def _replace_current(self) -> None:
        if self._editor is None or not self._ranges or self._current_index < 0:
            return

        start, end = self._ranges[self._current_index]
        replacement = self.replace_edit.text()
        cursor = self._editor.textCursor()
        cursor.beginEditBlock()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(replacement)
        cursor.endEditBlock()

        new_pos = start + len(replacement)
        self._last_query = ""
        self._run_search()

        if self._ranges:
            for i, (s, _) in enumerate(self._ranges):
                if s >= new_pos:
                    self._current_index = i
                    break
            else:
                self._current_index = len(self._ranges) - 1
            self._update_status()
            self._apply_highlights()
            self._scroll_to_current(select=False)

    def _replace_all(self) -> None:
        if self._editor is None or not self._ranges:
            return

        replacement = self.replace_edit.text()
        text = self._editor.toPlainText()
        query = self.find_edit.text()
        flags = 0 if self.case_btn.isChecked() else re.IGNORECASE
        if self.word_btn.isChecked():
            pattern = r"\b" + re.escape(query) + r"\b"
        else:
            pattern = re.escape(query)

        new_text, count = re.subn(pattern, replacement, text, flags=flags)
        if count == 0:
            return

        cursor = self._editor.textCursor()
        pos = cursor.position()
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(new_text)
        cursor.endEditBlock()
        cursor.setPosition(min(pos, len(new_text)))
        self._editor.setTextCursor(cursor)

        self._last_query = ""
        self._run_search()
        self.status_label.setText(f"Заменено: {count}")
        self.status_label.setProperty("matchState", "found")
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
