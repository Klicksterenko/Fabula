"""Панель переводчика: перевод, вставка и замена текста.

Окно с двумя текстовыми полями: исходный текст слева, перевод справа.
Три режима использования:

- **Перевести** (:kbd:`Ctrl+Enter`) — перевод появляется справа,
  в редактор ничего не попадает.
- **Перевести и вставить** (:kbd:`Ctrl+Shift+Enter`) — перевод
  дописывается в конец активной вкладки редактора.
- **Перевести и заменить** (:kbd:`Ctrl+Alt+Enter`) — перевод заменяет
  выделенный фрагмент в редакторе.

Есть авто-перевод: при включённом чекбоксе перевод запускается через
0.5 секунды после окончания ввода. Это работает и при вводе в поле
исходного текста, и при смене языка.

Поток выполнения перевода:

1. Пользователь нажимает кнопку или срабатывает таймер авто-перевода.
2. Создаётся :class:`~PySide6.QtCore.QThread`, в него перемещается
   :class:`~rpformatter.features.editor.services.translation.TranslateWorker`.
3. Воркер синхронно делает HTTP-запрос через
   :func:`~rpformatter.features.editor.services.translation.translate_text`.
4. Результат приходит через сигнал ``finished`` или ``failed``.
5. Обработчик проверяет, что текст в поле не изменился за время
   перевода — иначе результат отбрасывается, а таймер авто-перевода
   перезапускается.
6. Применяется действие (показать / вставить / заменить), поток
   и воркер удаляются.

Пока перевод идёт, кнопки действий заблокированы, но поля ввода
и выпадающие списки активны — пользователь может продолжать набирать
или менять языки. Параллельные переводы не запускаются: пока жив
предыдущий поток, новые запросы игнорируются.
"""

from __future__ import annotations

from typing import Literal, Optional

import qtawesome as qta
from PySide6.QtCore import QSize, Qt, QThread, QTimer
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

from rpformatter.app.theme import TEMPLATES_POPUP_QSS, apply_panel_ui_fonts
from rpformatter.features.editor.domain.languages import LANG_OPTIONS
from rpformatter.features.editor.services.translation import TranslateWorker
from rpformatter.features.editor.ui.actions import insert_text
from rpformatter.shared.shortcuts.shortcuts import ShortcutCenter, shortcut_label

TranslateAction = Literal["only", "insert", "replace"]
"""Режим применения перевода: показать, вставить или заменить."""


class TranslatorPopup(QDialog):
    """Панель переводчика: горизонтальное расположение, авто-перевод без блокировки ввода.

    Окно не модальное: пользователь может продолжать работать с
    редактором, пока переводчик открыт. Горячие клавиши редактора
    на время показа отключаются через
    :meth:`~rpformatter.shared.shortcuts.shortcuts.ShortcutCenter.set_group_enabled`,
    чтобы :kbd:`Ctrl+Enter` и подобные не срабатывали в фоне.
    """

    def __init__(
            self,
            parent: Optional[QWidget] = None,
            shortcut_center: ShortcutCenter | None = None,
    ) -> None:
        """Создаёт попап и настраивает горячие клавиши.

        Args:
            parent: Родительский виджет. Обычно
                :class:`~rpformatter.features.editor.ui.widgets.output_editor.OutputEditor`.
            shortcut_center: Общий центр горячих клавиш. Если ``None``,
                группа «translator» не регистрируется и горячие
                клавиши внутри попапа работать не будут. В обычной
                работе всегда передаётся.
        """
        super().__init__(parent)
        self._shortcut_center = shortcut_center
        self._editor = None
        self._selection_start = -1
        self._selection_end = -1
        self._has_editor_selection = False
        self._thread: Optional[QThread] = None
        self._worker: Optional[TranslateWorker] = None
        self._pending_action: TranslateAction = "only"
        self._requested_text: str = ""

        self._auto_translate_timer = QTimer(self)
        self._auto_translate_timer.setSingleShot(True)
        self._auto_translate_timer.setInterval(500)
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

        left_col = QVBoxLayout()
        left_col.addWidget(QLabel("Исходный текст:"))
        self.source_edit = QTextEdit()
        self.source_edit.setPlaceholderText("Введите текст или выделите фрагмент в редакторе…")
        self.source_edit.setMinimumHeight(160)
        left_col.addWidget(self.source_edit)
        edit_row.addLayout(left_col, stretch=1)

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
        """Заполняет выпадающий список языков.

        Args:
            combo: Комбобокс для заполнения.
            include_auto: Включать ли язык ``"auto"`` (автоопределение).
                Для списка целевого языка — ``False``: переводить
                на «авто» нельзя.
        """
        combo.clear()
        for code, label in LANG_OPTIONS:
            if code == "auto" and not include_auto:
                continue
            combo.addItem(label, code)

    @staticmethod
    def _lang_index(combo: QComboBox, code: str) -> int:
        """Возвращает индекс языка в комбобоксе по ISO-коду.

        Если код не найден — возвращает ``0`` (первый язык). Это
        безопасный fallback: лучше показать «Авто» или первый
        доступный язык, чем пустой комбобокс.
        """
        for i in range(combo.count()):
            if combo.itemData(i) == code:
                return i
        return 0

    def _set_lang_combo(self, combo: QComboBox, code: str) -> None:
        """Устанавливает язык в комбобоксе без лишнего эмита сигнала.

        Если индекс уже совпадает — ничего не делает. Иначе сигнал
        ``currentIndexChanged`` вызовет авто-перевод, что при обмене
        языков через :meth:`_swap_languages` привело бы к запуску
        двух переводов подряд.
        """
        idx = self._lang_index(combo, code)
        if combo.currentIndex() != idx:
            combo.setCurrentIndex(idx)

    # ---------- Логика авто-перевода ----------

    def _on_text_changed(self) -> None:
        """Перезапускает таймер авто-перевода при вводе текста.

        Вызывается на каждое изменение в :attr:`source_edit`. Таймер
        сбрасывается — перевод начнётся только когда пользователь
        остановится на 0.5 секунды.
        """
        if self.auto_check.isChecked():
            self._auto_translate_timer.stop()
            self._auto_translate_timer.start()

    def _on_auto_trigger(self) -> None:
        """Перезапускает таймер авто-перевода при смене языка.

        Сигнал от обоих комбобоксов. Смена языка означает, что
        предыдущий перевод неактуален, и его нужно повторить.
        """
        if self.auto_check.isChecked():
            self._auto_translate_timer.stop()
            self._auto_translate_timer.start()

    def _auto_translate(self) -> None:
        """Запускает перевод по таймеру, если авто-перевод ещё включён.

        Проверка флага нужна, потому что таймер мог быть запущен до
        того, как пользователь его снял.
        """
        if self.auto_check.isChecked():
            self._run_translate("only")

    def _on_auto_state_changed(self, state: int) -> None:
        """Обрабатывает переключение чекбокса авто-перевода.

        При включении сразу запускает перевод текущего текста —
        почти без задержки, потому что пользователь явно этого
        захотел. При выключении останавливает таймер, если он был
        запущен.
        """
        if state == Qt.CheckState.Checked.value:
            self._auto_translate_timer.start(10)
        else:
            self._auto_translate_timer.stop()

    # ---------- Языки и замена ----------

    def _swap_languages(self) -> None:
        """Меняет языки источника и назначения местами.

        Дополнительно меняет содержимое полей: если справа уже есть
        перевод, он становится новым исходным текстом, а прежний
        исходный текст — новым переводом. Это позволяет быстро
        проверить, как переводится в обратную сторону.

        Если справа пусто, содержимое полей не трогается — меняются
        только языки.

        Специальный случай: если исходный язык был ``"auto"``,
        после обмена он заменяется на конкретный язык (``"ru"`` или
        ``"en"``) — потому что «автоопределение» в качестве целевого
        языка бессмысленно.
        """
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
        """Привязывает редактор и подставляет выделение.

        Вызывается при открытии попапа: в поле исходного текста
        попадает то, что пользователь выделил в редакторе перед
        открытием. Если выделения не было, поле очищается.

        Если авто-перевод включён, выделенный текст переводится
        сразу. Если выделения нет, поле пустое и перевода не будет.

        Args:
            editor: Активный :class:`SmartTextEdit` или ``None``,
                если открывать нечего.
        """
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

            if self.auto_check.isChecked():
                self._auto_translate_timer.start(10)

        self._update_replace_enabled()

    def _update_replace_enabled(self) -> None:
        """Обновляет доступность кнопки «Перевести и заменить».

        Кнопка активна, только когда есть и выделение в редакторе,
        и переводчик не занят. Подсказка кнопки меняется в
        зависимости от причины недоступности.
        """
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
        """Сообщает в статусной строке о совпадении языков.

        Если источник и цель совпадают, перевод бессмысленен —
        предупреждаем об этом заранее. Сообщение убирается, когда
        языки снова различаются.
        """
        src = self.source_lang.currentData()
        dst = self.target_lang.currentData()
        if src and src == dst and src != "auto":
            self.status_label.setText("Языки источника и перевода совпадают")
        else:
            if self.status_label.text() == "Языки источника и перевода совпадают":
                self.status_label.clear()

    def _current_langs(self) -> tuple[str, str]:
        """Возвращает текущую пару языков ``(источник, цель)``."""
        return (
            str(self.source_lang.currentData() or "auto"),
            str(self.target_lang.currentData() or "en"),
        )

    # ---------- Управление состоянием ----------

    def _set_busy(self, busy: bool) -> None:
        """Переключает интерфейс в режим «идёт перевод».

        Кнопки действий блокируются, поля ввода и комбобоксы остаются
        активными — пользователь может набирать дальше. Статусная
        строка показывает прогресс или результат.

        Args:
            busy: ``True`` при старте перевода, ``False`` по завершении.
        """
        self.translate_btn.setEnabled(not busy)
        self.insert_btn.setEnabled(not busy)
        self.replace_btn.setEnabled(not busy and self._has_editor_selection)
        if busy:
            self.status_label.setText("Перевод…")
        else:
            self.status_label.setText("Готово" if self.result_edit.toPlainText() else "")

    # ---------- Действия перевода ----------

    def _translate_only(self) -> None:
        """Перевести текст и показать результат справа.

        Останавливает таймер авто-перевода, чтобы отложенный вызов
        не сработал поверх этого.
        """
        self._auto_translate_timer.stop()
        self._run_translate("only")

    def _translate_and_insert(self) -> None:
        """Перевести текст и вставить в конец активного редактора."""
        self._auto_translate_timer.stop()
        self._run_translate("insert")

    def _translate_and_replace(self) -> None:
        """Перевести текст и заменить выделение в редакторе.

        Ничего не делает, если выделения нет: без него заменять
        нечего, а вставка в текущую позицию — это другое действие
        (см. :meth:`_translate_and_insert`).
        """
        if not self._has_editor_selection:
            return
        self._auto_translate_timer.stop()
        self._run_translate("replace")

    def _show_result(self, text: str) -> None:
        """Показывает результат перевода в правом поле."""
        self.result_edit.setPlainText(text)
        self.status_label.setText("Готово")

    def _apply_insert(self, text: str) -> None:
        """Вставляет перевод в редактор в текущую позицию курсора.

        Отличие от замены: не требует выделения, текст добавляется
        после курсора через
        :func:`~rpformatter.features.editor.ui.actions.insert_text`.
        """
        self.result_edit.setPlainText(text)
        if self._editor is None:
            QMessageBox.warning(self, "Переводчик", "Нет активного редактора.")
            return
        insert_text(self._editor, text)
        self.status_label.setText("Вставлено в редактор")

    def _apply_replace(self, text: str) -> None:
        """Заменяет выделенный фрагмент в редакторе на перевод.

        Использует сохранённые позиции ``_selection_start`` и
        ``_selection_end``. После замены позиция конца обновляется —
        если пользователь захочет повторить замену, она сработает
        на вновь вставленном тексте.
        """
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
        """Запускает перевод в отдельном потоке.

        Проверяет, что есть что переводить, языки различаются и
        предыдущий перевод не идёт. Затем создаёт :class:`QThread`
        и :class:`TranslateWorker`, перемещает воркер в поток,
        соединяет сигналы и запускает.

        Порядок вызовов важен: ``moveToThread`` делается до ``start``,
        иначе сигналы приходят не туда. Сигналы результата подключены
        через ``QueuedConnection`` — это гарантирует, что они
        выполняются в главном потоке, где и живут виджеты.

        Args:
            action: Что делать с переводом после получения результата:
                показать, вставить или заменить.
        """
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

        if self._thread is not None and self._thread.isRunning():
            return

        self._requested_text = text
        self._pending_action = action
        self._set_busy(True)

        self._thread = QThread(self)
        self._worker = TranslateWorker(text, src, dst)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_translate_finished, Qt.ConnectionType.QueuedConnection)
        self._worker.failed.connect(self._on_translate_failed, Qt.ConnectionType.QueuedConnection)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.start()

    def _on_translate_finished(self, result: str) -> None:
        """Обрабатывает успешный перевод.

        Если за время перевода пользователь изменил исходный текст —
        результат отбрасывается как устаревший, а таймер авто-перевода
        запускается заново. Иначе применяется действие, сохранённое
        в :attr:`_pending_action`.

        В любом случае (включая случай устаревшего результата) поток
        и воркер удаляются через :meth:`_finish_translate_job`.
        """
        current_text = self.source_edit.toPlainText().strip()
        if current_text != self._requested_text:
            self._finish_translate_job()
            if self.auto_check.isChecked() and current_text:
                self._auto_translate_timer.start()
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
        """Обрабатывает ошибку перевода.

        Показывает диалог с сообщением и обновляет статусную строку.
        Поток и воркер удаляются в любом случае.
        """
        try:
            QMessageBox.warning(self, "Ошибка перевода", message)
            self.status_label.setText("Ошибка")
        finally:
            self._finish_translate_job()

    def _finish_translate_job(self) -> None:
        """Завершает поток перевода и удаляет воркер.

        Останавливает поток через ``quit`` и ждёт до трёх секунд.
        Если поток не успел завершиться, ``deleteLater`` отложит
        удаление до следующего цикла событий — так мы не блокируем UI.
        """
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
        """При показе отключает горячие клавиши редактора.

        Иначе :kbd:`Ctrl+Enter` и подобные срабатывали бы и в
        переводчике, и в редакторе одновременно. Группа «editor»
        снова включится в :meth:`hideEvent` и :meth:`closeEvent`.

        Фокус переносится в поле исходного текста — чтобы
        пользователь сразу мог начать печатать.
        """
        super().showEvent(event)
        if self._shortcut_center is not None:
            self._shortcut_center.set_group_enabled("editor", False)
        self.source_edit.setFocus()

    def hideEvent(self, event) -> None:
        """Возвращает горячие клавиши редактора при скрытии.

        Симметрично :meth:`showEvent`. Вызывается и при скрытии,
        и при закрытии диалога.
        """
        if self._shortcut_center is not None:
            self._shortcut_center.set_group_enabled("editor", True)
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        """Корректно завершает поток и восстанавливает горячие клавиши.

        Если перевод ещё идёт, останавливает поток: сначала через
        ``quit`` с таймаутом, потом ``terminate`` — крайняя мера,
        потому что HTTP-запрос через ``urllib`` не реагирует на
        мягкую остановку.
        """
        if self._shortcut_center is not None:
            self._shortcut_center.set_group_enabled("editor", True)
        self._auto_translate_timer.stop()
        if self._thread is not None and self._thread.isRunning():
            self._thread.quit()
            if not self._thread.wait(2000):
                self._thread.terminate()
                self._thread.wait(1000)
        super().closeEvent(event)
