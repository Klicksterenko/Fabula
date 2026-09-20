from __future__ import annotations

from typing import Literal, Optional

TranslateAction = Literal["only", "insert", "replace"]

import qtawesome as qta
from PySide6.QtCore import QObject, QSize, Qt, QThread, Signal, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.translator import translate_text
from rpformatter.gui.theme import TEMPLATES_POPUP_QSS, apply_panel_ui_fonts
from rpformatter.gui.widgets.output_editor.actions import insert_text
from rpformatter.gui.widgets.output_editor.shortcuts import ShortcutCenter, shortcut_label

LANG_OPTIONS: list[tuple[str, str]] = [
    ("auto", "Авто"),
    ("ru", "Русский"),
    ("en", "Английский"),
    ("uk", "Украинский"),
    ("de", "Немецкий"),
    ("fr", "Французский"),
    ("es", "Испанский"),
    ("it", "Итальянский"),
    ("pl", "Польский"),
    ("ja", "Японский"),
    ("zh-CN", "Китайский"),
    ("ko", "Корейский"),
]


class _TranslateWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, text: str, source_lang: str, target_lang: str) -> None:
        super().__init__()
        self._text = text
        self._source_lang = source_lang
        self._target_lang = target_lang

    def run(self) -> None:
        try:
            result = translate_text(
                self._text,
                source_lang=self._source_lang,
                target_lang=self._target_lang,
            )
            self.finished.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class TranslatorPopup(QDialog):
    """Панель переводчика: горизонтальное расположение, авто-перевод без блокировки ввода."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        shortcut_center: ShortcutCenter | None = None,
    ) -> None:
        super().__init__(parent)
        self._shortcut_center = shortcut_center
        self._editor = None
        self._selection_start = -1
        self._selection_end = -1
        self._has_editor_selection = False
        self._thread: Optional[QThread] = None
        self._worker: Optional[_TranslateWorker] = None
        self._pending_action: TranslateAction = "only"
        self._requested_text: str = ""  # текст, для которого запущен текущий перевод

        # Авто-перевод
        self._auto_translate_timer = QTimer(self)
        self._auto_translate_timer.setSingleShot(True)
        self._auto_translate_timer.setInterval(500)  # 0.5 сек после остановки ввода
        self._auto_translate_timer.timeout.connect(self._auto_translate)

        self.setWindowTitle("Переводчик")
        self.setMinimumSize(1280, 720)
        self.setWindowFlags(Qt.WindowType.Tool)
        self.setModal(False)
        self.setStyleSheet(TEMPLATES_POPUP_QSS)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # --- Верхняя панель с языками ---
        lang_row = QHBoxLayout()
        lang_row.addWidget(QLabel("Из:"))
        self.source_lang = QComboBox()
        self._fill_lang_combo(self.source_lang)
        lang_row.addWidget(self.source_lang, stretch=1)

        self.swap_langs_btn = QPushButton()
        self.swap_langs_btn.setIcon(qta.icon("fa5s.exchange-alt", color="#d4d4d4"))
        self.swap_langs_btn.setIconSize(QSize(16, 16))
        self.swap_langs_btn.setFixedSize(36, 32)
        self.swap_langs_btn.setToolTip(
            f"Поменять языки местами ({shortcut_label('translate_swap_langs')})"
        )
        self.swap_langs_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.swap_langs_btn.clicked.connect(self._swap_languages)
        lang_row.addWidget(self.swap_langs_btn)

        lang_row.addWidget(QLabel("В:"))
        self.target_lang = QComboBox()
        self._fill_lang_combo(self.target_lang, include_auto=False)
        self.target_lang.setCurrentIndex(self._lang_index(self.target_lang, "en"))
        lang_row.addWidget(self.target_lang, stretch=1)
        layout.addLayout(lang_row)

        # --- Чекбокс авто-перевода ---
        self.auto_check = QCheckBox("Авто-перевод (при паузе ввода или смене языка)")
        self.auto_check.setToolTip("Переводить автоматически через 0.5 секунды после окончания ввода")
        self.auto_check.setChecked(True)
        layout.addWidget(self.auto_check)

        # --- Горизонтальное размещение исходного текста и перевода ---
        edit_row = QHBoxLayout()
        edit_row.setSpacing(15)

        # Левая колонка: исходный текст
        left_col = QVBoxLayout()
        left_col.addWidget(QLabel("Исходный текст:"))
        self.source_edit = QTextEdit()
        self.source_edit.setPlaceholderText("Введите текст или выделите фрагмент в редакторе…")
        self.source_edit.setMinimumHeight(160)
        left_col.addWidget(self.source_edit)
        edit_row.addLayout(left_col, stretch=1)

        # Правая колонка: перевод
        right_col = QVBoxLayout()
        right_col.addWidget(QLabel("Перевод:"))
        self.result_edit = QTextEdit()
        self.result_edit.setPlaceholderText("Результат появится здесь")
        self.result_edit.setReadOnly(True)
        self.result_edit.setMinimumHeight(160)
        right_col.addWidget(self.result_edit)
        edit_row.addLayout(right_col, stretch=1)

        layout.addLayout(edit_row)

        self.status_label = QLabel("")
        self.status_label.setObjectName("CharCounter")
        layout.addWidget(self.status_label)

        # --- Кнопки действий ---
        btn_row = QHBoxLayout()
        self.translate_btn = QPushButton()
        self.translate_btn.setIcon(qta.icon("fa5s.language", color="#d4d4d4"))
        self.translate_btn.setText(f"Перевести ({shortcut_label('translate_only')})")
        self.translate_btn.setToolTip(
            f"Только перевод в окно ({shortcut_label('translate_only')})"
        )
        self.translate_btn.clicked.connect(self._translate_only)

        self.insert_btn = QPushButton(
            f"Перевести и вставить ({shortcut_label('translate_insert')})"
        )
        self.insert_btn.setToolTip(
            f"Перевести и вставить в редактор ({shortcut_label('translate_insert')})"
        )
        self.insert_btn.clicked.connect(self._translate_and_insert)

        self.replace_btn = QPushButton(
            f"Перевести и заменить ({shortcut_label('translate_replace')})"
        )
        self.replace_btn.setToolTip(
            f"Заменить выделенный текст в редакторе ({shortcut_label('translate_replace')})"
        )
        self.replace_btn.clicked.connect(self._translate_and_replace)

        close_btn = QPushButton(f"Закрыть ({shortcut_label('translate_close')})")
        close_btn.setObjectName("SecondaryButton")
        close_btn.setToolTip(f"Закрыть окно ({shortcut_label('translate_close')})")
        close_btn.clicked.connect(self.close)

        for btn in (self.translate_btn, self.insert_btn, self.replace_btn):
            btn_row.addWidget(btn)
        btn_row.addStretch(1)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        # --- Сигналы для авто-перевода ---
        self.source_edit.textChanged.connect(self._on_text_changed)
        self.source_lang.currentIndexChanged.connect(self._on_auto_trigger)
        self.target_lang.currentIndexChanged.connect(self._on_auto_trigger)
        self.auto_check.stateChanged.connect(self._on_auto_state_changed)
        self.source_lang.currentIndexChanged.connect(self._on_langs_changed)
        self.target_lang.currentIndexChanged.connect(self._on_langs_changed)

        # --- Горячие клавиши через общий ShortcutCenter ---
        if self._shortcut_center is not None:
            self._shortcut_center.bind_group(
                "translator",
                self,
                {
                    "translate_only": self._translate_only,
                    "translate_insert": self._translate_and_insert,
                    "translate_replace": self._translate_and_replace,
                    "translate_swap_langs": self._swap_languages,
                    "translate_close": self.close,
                },
                text_edits={
                    "translate_only": self.source_edit,
                    "translate_insert": self.source_edit,
                    "translate_replace": self.source_edit,
                    "translate_swap_langs": self.source_edit,
                },
            )

        apply_panel_ui_fonts(self)

    # ---------- Инициализация комбобоксов ----------
    @staticmethod
    def _fill_lang_combo(combo: QComboBox, *, include_auto: bool = True) -> None:
        combo.clear()
        for code, label in LANG_OPTIONS:
            if code == "auto" and not include_auto:
                continue
            combo.addItem(label, code)

    @staticmethod
    def _lang_index(combo: QComboBox, code: str) -> int:
        for i in range(combo.count()):
            if combo.itemData(i) == code:
                return i
        return 0

    def _set_lang_combo(self, combo: QComboBox, code: str) -> None:
        idx = self._lang_index(combo, code)
        if combo.currentIndex() != idx:
            combo.setCurrentIndex(idx)

    # ---------- Логика авто-перевода ----------
    def _on_text_changed(self) -> None:
        if self.auto_check.isChecked():
            self._auto_translate_timer.stop()
            self._auto_translate_timer.start()

    def _on_auto_trigger(self) -> None:
        """Смена языка или чекбокса – запускаем авто-перевод (если включён)."""
        if self.auto_check.isChecked():
            self._auto_translate_timer.stop()
            self._auto_translate_timer.start()

    def _auto_translate(self) -> None:
        if self.auto_check.isChecked():
            self._run_translate("only")

    def _on_auto_state_changed(self, state: int) -> None:
        if state == Qt.CheckState.Checked.value:
            # Если включили авто – сразу переведём текущий текст
            self._auto_translate_timer.start(10)  # почти мгновенно
        else:
            self._auto_translate_timer.stop()

    # ---------- Языки и замена ----------
    def _swap_languages(self) -> None:
        src_code = str(self.source_lang.currentData() or "auto")
        dst_code = str(self.target_lang.currentData() or "en")

        new_src = dst_code
        new_dst = src_code if src_code != "auto" else ("ru" if dst_code == "en" else "en")

        self._set_lang_combo(self.source_lang, new_src)
        self._set_lang_combo(self.target_lang, new_dst)

        result_text = self.result_edit.toPlainText()
        if result_text.strip():
            source_text = self.source_edit.toPlainText()
            self.source_edit.setPlainText(result_text)
            self.result_edit.setPlainText(source_text)

        self._on_langs_changed()

    def set_editor(self, editor) -> None:
        """Привязывает активный редактор и подставляет выделение."""
        self._editor = editor
        self._selection_start = -1
        self._selection_end = -1
        self._has_editor_selection = False
        self.source_edit.clear()
        self.result_edit.clear()
        self.status_label.clear()

        if editor is None:
            self._update_replace_enabled()
            return

        cursor = editor.textCursor()
        selected = cursor.selectedText().replace("\u2029", "\n")
        if selected.strip():
            self.source_edit.setPlainText(selected)
            self._selection_start = cursor.selectionStart()
            self._selection_end = cursor.selectionEnd()
            self._has_editor_selection = True

            # Если включён авто-перевод – переведём выделение сразу
            if self.auto_check.isChecked():
                self._auto_translate_timer.start(10)

        self._update_replace_enabled()

    def _update_replace_enabled(self) -> None:
        can_replace = (
                self._editor is not None
                and self._has_editor_selection
                and self._selection_start >= 0
                and self._selection_end > self._selection_start
        )
        busy = self._thread is not None and self._thread.isRunning()
        self.replace_btn.setEnabled(can_replace and not busy)
        tip = (
            "Заменить выделенный фрагмент в редакторе переводом"
            if can_replace
            else "Выделите текст в редакторе перед открытием переводчика"
        )
        self.replace_btn.setToolTip(tip + f" ({shortcut_label('translate_replace')})")

    def _on_langs_changed(self) -> None:
        src = self.source_lang.currentData()
        dst = self.target_lang.currentData()
        if src and src == dst and src != "auto":
            self.status_label.setText("Языки источника и перевода совпадают")
        else:
            if self.status_label.text() == "Языки источника и перевода совпадают":
                self.status_label.clear()

    def _current_langs(self) -> tuple[str, str]:
        return (
            str(self.source_lang.currentData() or "auto"),
            str(self.target_lang.currentData() or "en"),
        )

    # ---------- Управление состоянием ----------
    def _set_busy(self, busy: bool) -> None:
        # Не блокируем поля ввода, комбобоксы и чекбокс, чтобы пользователь мог продолжать ввод
        self.translate_btn.setEnabled(not busy)
        self.insert_btn.setEnabled(not busy)
        self.replace_btn.setEnabled(not busy and self._has_editor_selection)
        if busy:
            self.status_label.setText("Перевод…")
        else:
            self.status_label.setText("Готово" if self.result_edit.toPlainText() else "")

    # ---------- Действия перевода ----------
    def _translate_only(self) -> None:
        self._auto_translate_timer.stop()  # отменяем отложенный авто-перевод
        self._run_translate("only")

    def _translate_and_insert(self) -> None:
        self._auto_translate_timer.stop()
        self._run_translate("insert")

    def _translate_and_replace(self) -> None:
        if not self._has_editor_selection:
            return
        self._auto_translate_timer.stop()
        self._run_translate("replace")

    def _show_result(self, text: str) -> None:
        self.result_edit.setPlainText(text)
        self.status_label.setText("Готово")

    def _apply_insert(self, text: str) -> None:
        self.result_edit.setPlainText(text)
        if self._editor is None:
            QMessageBox.warning(self, "Переводчик", "Нет активного редактора.")
            return
        insert_text(self._editor, text)
        self.status_label.setText("Вставлено в редактор")

    def _apply_replace(self, text: str) -> None:
        self.result_edit.setPlainText(text)
        if self._editor is None or not self._has_editor_selection:
            QMessageBox.warning(self, "Переводчик", "Нет выделения для замены.")
            return
        cursor = self._editor.textCursor()
        cursor.setPosition(self._selection_start)
        cursor.setPosition(self._selection_end, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(text)
        self._editor.setTextCursor(cursor)
        self._selection_end = self._selection_start + len(text)
        self.status_label.setText("Выделение заменено")

    def _run_translate(self, action: TranslateAction) -> None:
        text = self.source_edit.toPlainText().strip()
        if not text:
            return

        src, dst = self._current_langs()
        if src == dst and src != "auto":
            QMessageBox.warning(
                self,
                "Переводчик",
                "Выберите разные языки (или «Авто» для источника).",
            )
            return

        # Если предыдущий перевод ещё выполняется, не запускаем новый (он будет проигнорирован позже)
        if self._thread is not None and self._thread.isRunning():
            return

        self._requested_text = text  # запоминаем текст, для которого запущен перевод
        self._pending_action = action
        self._set_busy(True)

        self._thread = QThread(self)
        self._worker = _TranslateWorker(text, src, dst)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_translate_finished, Qt.ConnectionType.QueuedConnection)
        self._worker.failed.connect(self._on_translate_failed, Qt.ConnectionType.QueuedConnection)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.start()

    def _on_translate_finished(self, result: str) -> None:
        current_text = self.source_edit.toPlainText().strip()
        if current_text != self._requested_text:
            # Текст изменился во время перевода – перезапускаем таймер авто-перевода, если он включён
            self._finish_translate_job()
            if self.auto_check.isChecked() and current_text:
                self._auto_translate_timer.start()  # запустим с той же задержкой
            return

        try:
            if self._pending_action == "only":
                self._show_result(result)
            elif self._pending_action == "insert":
                self._apply_insert(result)
            else:
                self._apply_replace(result)
        finally:
            self._finish_translate_job()

    def _on_translate_failed(self, message: str) -> None:
        try:
            QMessageBox.warning(self, "Ошибка перевода", message)
            self.status_label.setText("Ошибка")
        finally:
            self._finish_translate_job()

    def _finish_translate_job(self) -> None:
        thread = self._thread
        worker = self._worker
        self._thread = None
        self._worker = None
        if thread is not None:
            if thread.isRunning():
                thread.quit()
                thread.wait(3000)
            thread.deleteLater()
        if worker is not None:
            worker.deleteLater()
        self._set_busy(False)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._shortcut_center is not None:
            self._shortcut_center.set_group_enabled("editor", False)
        self.source_edit.setFocus()

    def hideEvent(self, event) -> None:
        if self._shortcut_center is not None:
            self._shortcut_center.set_group_enabled("editor", True)
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        if self._shortcut_center is not None:
            self._shortcut_center.set_group_enabled("editor", True)
        self._auto_translate_timer.stop()
        if self._thread is not None and self._thread.isRunning():
            self._thread.quit()
            if not self._thread.wait(2000):
                self._thread.terminate()
                self._thread.wait(1000)
        super().closeEvent(event)