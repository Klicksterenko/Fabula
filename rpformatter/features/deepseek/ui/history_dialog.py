"""Диалог просмотра, поиска и экспорта перехваченной истории чата DeepSeek."""
from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)


class _TurnCardWidget(QWidget):
    """Компактная карточка одного хода в левой ленте."""

    def __init__(self, index: int, msg: dict, parent: QWidget | None = None):
        super().__init__(parent)
        role = msg.get("role", "assistant")
        is_user = role == "user"
        content = (msg.get("content") or "").strip()
        has_thinking = bool((msg.get("thinking") or "").strip())

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(10)

        # Цветной индикатор роли слева
        stripe = QFrame(self)
        stripe.setFixedWidth(3)
        stripe.setStyleSheet(
            f"background-color: {'#2563eb' if is_user else '#10b981'}; border-radius: 1px;"
        )
        root.addWidget(stripe)

        body = QVBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(4)

        # Верхняя строка: номер + роль + бейдж мыслей + кол-во слов
        header = QHBoxLayout()
        header.setSpacing(6)

        who_lbl = QLabel(f"#{index} · {'Игрок' if is_user else 'DeepSeek'}", self)
        who_lbl.setStyleSheet(
            f"font-size: 9.5pt; font-weight: 700; color: {'#60a5fa' if is_user else '#34d399'};"
        )
        header.addWidget(who_lbl)

        if has_thinking:
            think_badge = QLabel("💭 Think", self)
            think_badge.setStyleSheet(
                "font-size: 8pt; color: #c084fc; background: rgba(192, 132, 252, 0.14); "
                "border-radius: 4px; padding: 1px 5px;"
            )
            header.addWidget(think_badge)

        header.addStretch(1)

        words = len(content.split())
        stats_lbl = QLabel(f"{words} сл.", self)
        stats_lbl.setStyleSheet("font-size: 8.5pt; color: #71717a;")
        header.addWidget(stats_lbl)

        body.addLayout(header)

        # Превью текста (2 строки)
        clean_preview = " ".join(content.split())
        if len(clean_preview) > 115:
            clean_preview = clean_preview[:115].rstrip() + "…"
        if not clean_preview:
            clean_preview = "(пустое сообщение)"

        preview_lbl = QLabel(clean_preview, self)
        preview_lbl.setWordWrap(True)
        preview_lbl.setStyleSheet("font-size: 9.5pt; color: #a1a1aa; line-height: 1.25;")
        body.addWidget(preview_lbl)

        root.addLayout(body, stretch=1)


class ChatHistoryDialog(QDialog):
    """Интерактивный инспектор полной активной ветки сообщений DeepSeek."""

    def __init__(self, messages: list[dict], parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("ChatHistoryDialog")
        self._all_messages = messages or []
        self._filtered: list[tuple[int, dict]] = []
        self._current_msg: dict | None = None
        self._view_mode: str = "content"  # "content" | "thinking"

        self.setWindowTitle("Хроника сцены — История чата DeepSeek")
        self.resize(1120, 720)
        self.setMinimumSize(860, 560)

        try:
            from rpformatter.app.theme import CHAT_HISTORY_DIALOG_QSS
            if not CHAT_HISTORY_DIALOG_QSS.startswith("/* Не найден"):
                self.setStyleSheet(CHAT_HISTORY_DIALOG_QSS)
        except Exception:
            pass

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ==================== 1. ШАПКА И ФИЛЬТРЫ ====================
        header = QWidget(self)
        header.setObjectName("HistoryHeader")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(18, 14, 18, 14)
        h_layout.setSpacing(14)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_lbl = QLabel("Хроника сцены", header)
        title_lbl.setObjectName("HistoryTitle")

        total_words = sum(len((m.get("content") or "").split()) for m in self._all_messages)
        self._subtitle_lbl = QLabel(
            f"Всего ходов: {len(self._all_messages)} · Общий объём: {total_words:,} слов".replace(",", " "),
            header,
        )
        self._subtitle_lbl.setObjectName("HistorySubtitle")

        title_box.addWidget(title_lbl)
        title_box.addWidget(self._subtitle_lbl)
        h_layout.addLayout(title_box)

        h_layout.addStretch(1)

        # Сегментированные фильтр-пилюли
        self._filter_group = QButtonGroup(self)
        self._filter_group.setExclusive(True)

        pills_data = [
            ("Все", "all"),
            ("Игрок", "user"),
            ("DeepSeek", "assistant"),
            ("С мыслями", "thinking"),
        ]
        for idx, (label, key) in enumerate(pills_data):
            btn = QPushButton(label, header)
            btn.setObjectName("FilterPill")
            btn.setCheckable(True)
            btn.setProperty("filter_key", key)
            if idx == 0:
                btn.setChecked(True)
            self._filter_group.addButton(btn, idx)
            h_layout.addWidget(btn)

        self._filter_group.buttonClicked.connect(lambda _: self._apply_filter())

        # Строка поиска
        self._search = QLineEdit(header)
        self._search.setObjectName("HistorySearch")
        self._search.setPlaceholderText("🔍 Поиск по репликам и событиям...")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._apply_filter)
        h_layout.addWidget(self._search)

        root.addWidget(header)

        # ==================== 2. РАБОЧАЯ ОБЛАСТЬ ====================
        workspace = QWidget(self)
        w_layout = QVBoxLayout(workspace)
        w_layout.setContentsMargins(16, 14, 16, 14)

        splitter = QSplitter(Qt.Orientation.Horizontal, workspace)
        splitter.setObjectName("HistorySplitter")
        splitter.setChildrenCollapsible(False)

        # Левая колонка — таймлайн карточек
        self._list = QListWidget(splitter)
        self._list.setObjectName("TurnTimeline")
        self._list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self._list.currentRowChanged.connect(self._on_row_selected)

        # Правая колонка — карточка чтения
        reader_card = QFrame(splitter)
        reader_card.setObjectName("ReaderCard")
        rc_layout = QVBoxLayout(reader_card)
        rc_layout.setContentsMargins(0, 0, 0, 0)
        rc_layout.setSpacing(0)

        # Заголовок карточки чтения
        reader_header = QWidget(reader_card)
        reader_header.setObjectName("ReaderHeader")
        rh_layout = QHBoxLayout(reader_header)
        rh_layout.setContentsMargins(16, 10, 16, 10)
        rh_layout.setSpacing(10)

        self._role_badge = QLabel("DeepSeek", reader_header)
        self._role_badge.setObjectName("RoleBadgeAssistant")
        rh_layout.addWidget(self._role_badge)

        self._meta_lbl = QLabel("", reader_header)
        self._meta_lbl.setObjectName("MetaInfoLabel")
        rh_layout.addWidget(self._meta_lbl)

        rh_layout.addStretch(1)

        # Переключатель Текст / Thinking
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)

        self._btn_mode_text = QPushButton("Текст поста", reader_header)
        self._btn_mode_text.setObjectName("ModeTabBtn")
        self._btn_mode_text.setCheckable(True)
        self._btn_mode_text.setChecked(True)

        self._btn_mode_think = QPushButton("💭 Мысли (Thinking)", reader_header)
        self._btn_mode_think.setObjectName("ModeTabBtn")
        self._btn_mode_think.setCheckable(True)

        self._mode_group.addButton(self._btn_mode_text, 0)
        self._mode_group.addButton(self._btn_mode_think, 1)
        self._mode_group.buttonClicked.connect(self._on_view_mode_changed)

        rh_layout.addWidget(self._btn_mode_text)
        rh_layout.addWidget(self._btn_mode_think)

        rc_layout.addWidget(reader_header)

        # Поле рендера RP-текста
        self._viewer = QTextBrowser(reader_card)
        self._viewer.setObjectName("ReaderContent")
        self._viewer.setOpenExternalLinks(False)
        rc_layout.addWidget(self._viewer, stretch=1)

        splitter.addWidget(self._list)
        splitter.addWidget(reader_card)
        splitter.setSizes([370, 710])

        w_layout.addWidget(splitter, stretch=1)
        root.addWidget(workspace, stretch=1)

        # ==================== 3. НИЖНЯЯ ПАНЕЛЬ ====================
        footer = QWidget(self)
        footer.setObjectName("HistoryFooter")
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(18, 12, 18, 12)
        f_layout.setSpacing(10)

        self._btn_copy_one = QPushButton("Копировать ход", footer)
        self._btn_copy_one.setObjectName("ActionBtn")
        self._btn_copy_one.clicked.connect(self._copy_selected)
        f_layout.addWidget(self._btn_copy_one)

        # Блок копирования хвоста для Google AI OOC
        tail_box = QHBoxLayout()
        tail_box.setSpacing(6)

        self._tail_spin = QSpinBox(footer)
        self._tail_spin.setObjectName("TailCountSpin")
        self._tail_spin.setRange(2, 30)
        self._tail_spin.setValue(6)
        self._tail_spin.setToolTip("Количество последних сообщений для копирования")

        self._btn_copy_tail = QPushButton("Копировать последние (OOC)", footer)
        self._btn_copy_tail.setObjectName("ActionBtn")
        self._btn_copy_tail.clicked.connect(self._copy_tail)

        tail_box.addWidget(self._tail_spin)
        tail_box.addWidget(self._btn_copy_tail)
        f_layout.addLayout(tail_box)

        btn_export = QPushButton("Экспорт в .md", footer)
        btn_export.setObjectName("ActionBtn")
        btn_export.clicked.connect(self._export_markdown)
        f_layout.addWidget(btn_export)

        f_layout.addStretch(1)

        self._shown_lbl = QLabel("", footer)
        self._shown_lbl.setStyleSheet("color: #71717a; font-size: 9pt; margin-right: 8px;")
        f_layout.addWidget(self._shown_lbl)

        btn_close = QPushButton("Закрыть", footer)
        btn_close.setObjectName("PrimaryActionBtn")
        btn_close.clicked.connect(self.close)
        f_layout.addWidget(btn_close)

        root.addWidget(footer)

        self._apply_filter()

    # ------------------------------------------------------------------
    # Фильтрация и рендер
    # ------------------------------------------------------------------
    def _active_filter_key(self) -> str:
        btn = self._filter_group.checkedButton()
        return btn.property("filter_key") if btn else "all"

    def _apply_filter(self) -> None:
        self._rebuild_filter()

    def _rebuild_filter(
            self,
            preferred_id=None,
            preferred_index=None,
            follow_tail=False,
    ) -> None:
        query = self._search.text().strip().lower()
        role_val = self._active_filter_key()
        self._filtered = []
        self._list.clear()

        for idx, msg in enumerate(self._all_messages, 1):
            role = msg.get("role", "assistant")
            content = msg.get("content") or ""
            thinking = msg.get("thinking") or ""

            if role_val == "user" and role != "user":
                continue
            if role_val == "assistant" and role != "assistant":
                continue
            if role_val == "thinking" and not thinking.strip():
                continue
            if query and query not in content.lower() and query not in thinking.lower():
                continue

            self._filtered.append((idx, msg))
            item = QListWidgetItem(self._list)
            card = _TurnCardWidget(idx, msg, self._list)
            item.setSizeHint(QSize(0, max(68, card.sizeHint().height())))
            self._list.addItem(item)
            self._list.setItemWidget(item, card)

        self._shown_lbl.setText(f"Показано: {len(self._filtered)} из {len(self._all_messages)}")

        if self._filtered:
            selected_row = None

            if follow_tail:
                selected_row = len(self._filtered) - 1

            elif preferred_id is not None:
                selected_row = next(
                    (
                        row
                        for row, (_, msg) in enumerate(self._filtered)
                        if msg.get("id") == preferred_id
                    ),
                    None,
                )

            if selected_row is None and preferred_index is not None:
                selected_row = next(
                    (
                        row
                        for row, (index, _) in enumerate(self._filtered)
                        if index == preferred_index + 1
                    ),
                    None,
                )

            if selected_row is None:
                selected_row = len(self._filtered) - 1

            self._list.setCurrentRow(selected_row)

        else:
            self._current_msg = None
            self._viewer.clear()
            self._meta_lbl.setText("Ничего не найдено")

    def _on_row_selected(self, row: int) -> None:
        if not (0 <= row < len(self._filtered)):
            return
        idx, msg = self._filtered[row]
        self._current_msg = msg
        is_user = msg.get("role") == "user"
        self._role_badge.setText("Игрок" if is_user else "DeepSeek")
        self._role_badge.setObjectName("RoleBadgeUser" if is_user else "RoleBadgeAssistant")
        # Переприменяем стиль при смене objectName
        self._role_badge.style().unpolish(self._role_badge)
        self._role_badge.style().polish(self._role_badge)

        content = msg.get("content") or ""
        thinking = (msg.get("thinking") or "").strip()
        words = len(content.split())
        chars = len(content)
        msg_id = msg.get("id") or "live"
        self._meta_lbl.setText(f"Ход #{idx} · ID: {msg_id} · {words} слов ({chars} симв.)")

        # Активируем кнопку Thinking только если у сообщения есть размышления
        self._btn_mode_think.setVisible(bool(thinking))
        if not thinking and self._view_mode == "thinking":
            self._view_mode = "content"
            self._btn_mode_text.setChecked(True)

        self._render_current_message()

    def _on_view_mode_changed(self) -> None:
        self._view_mode = "thinking" if self._btn_mode_think.isChecked() else "content"
        self._render_current_message()

    def _render_current_message(self) -> None:
        if not self._current_msg:
            return
        raw_text = (
                       self._current_msg.get("thinking")
                       if self._view_mode == "thinking"
                       else self._current_msg.get("content")
                   ) or ""
        query = self._search.text().strip()
        formatted_html = self._format_rp_to_html(
            raw_text,
            is_thinking=(self._view_mode == "thinking"),
            highlight_query=query,
        )
        self._viewer.setHtml(formatted_html)

    @staticmethod
    def _format_rp_to_html(text: str, *, is_thinking: bool = False, highlight_query: str = "") -> str:
        """Превращает сырой RP-текст в аккуратно отформатированный HTML для чтения."""
        if not text.strip():
            return "Текст отсутствует."

        paragraphs = text.split("\n")
        html_blocks: list[str] = []

        for line in paragraphs:
            stripped = line.strip()
            if not stripped:
                continue

            if stripped == "---":
                html_blocks.append(
                    "<hr style='border:none; border-top:1px solid #3f3f46; margin:10px 0;'>"
                )
                continue

            escaped = html.escape(stripped)

            # 1. Мета-плашка локации и времени: [ Локация — Дата ]
            if escaped.startswith("[") and escaped.endswith("]") and "—" in escaped:
                html_blocks.append(
                    f"<div style='color:#71717a; font-size:9pt; margin:6px 0;'>"
                    f"{escaped}</div>"
                )
                continue

            # 2. Жирный текст (Имя / Акцент)
            escaped = re.sub(
                r"\*\*(.+?)\*\*",
                r"<b>\1</b>",
                escaped,
            )

            # 3. Действия и мысли в звёздочках (...)
            escaped = re.sub(
                r"\*(.+?)\*",
                r"<i>\1</i>",
                escaped,
            )

            # 4. Подсветка поискового запроса
            if highlight_query:
                pattern = re.compile(re.escape(html.escape(highlight_query)), re.IGNORECASE)
                escaped = pattern.sub(
                    lambda m: (
                        f"<span style='background:#facc15; color:#000;'>{m.group(0)}</span>"
                    ),
                    escaped,
                )

            text_color = "#c4b5fd" if is_thinking else "#e4e4e7"
            html_blocks.append(
                f"<p style='color:{text_color}; margin:0 0 8px 0; line-height:1.45;'>{escaped}</p>"
            )

        return (
                "<div style='font-family:Segoe UI, sans-serif; font-size:10.5pt;'>"
                + "".join(html_blocks)
                + "</div>"
        )

    # ------------------------------------------------------------------
    # Действия
    # ------------------------------------------------------------------
    def _flash_button(self, btn: QPushButton, temp_text: str) -> None:
        orig = btn.text()
        btn.setText(temp_text)
        btn.setEnabled(False)
        QTimer.singleShot(1100, lambda: (btn.setText(orig), btn.setEnabled(True)))

    def _copy_selected(self) -> None:
        if not self._current_msg:
            return
        field = "thinking" if self._view_mode == "thinking" else "content"
        QApplication.clipboard().setText(self._current_msg.get(field) or "")
        self._flash_button(self._btn_copy_one, "✓ Скопировано")

    def _copy_tail(self) -> None:
        count = self._tail_spin.value()
        tail = self._all_messages[-count:]
        chunks = []
        for m in tail:
            who = "ИГРОК" if m.get("role") == "user" else "DEEPSEEK"
            chunks.append(f"[{who}]:\n{(m.get('content') or '').strip()}")
        QApplication.clipboard().setText("\n\n---\n\n".join(chunks))
        self._flash_button(self._btn_copy_tail, f"✓ Скопировано ({len(tail)})")

    def _export_markdown(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт истории в Markdown", "deepseek_rp_history.md", "Markdown (*.md)"
        )
        if not path:
            return
        lines = []
        for idx, m in enumerate(self._all_messages, 1):
            who = "Игрок" if m.get("role") == "user" else "DeepSeek"
            lines.append(f"## #{idx} — {who}\n\n{(m.get('content') or '').strip()}\n")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n---\n\n".join(lines))

    def set_messages(self, messages: list[dict]) -> None:
        # Если пользователь находился на последней отображаемой реплике,
        # продолжаем следовать за концом истории.
        was_following_tail = (
                bool(self._filtered)
                and self._list.currentRow() == len(self._filtered) - 1
        )

        preferred_id = (
            self._current_msg.get("id")
            if self._current_msg else None
        )

        preferred_index = None
        if self._current_msg is not None:
            preferred_index = next(
                (
                    i for i, msg in enumerate(self._all_messages)
                    if msg is self._current_msg
                ),
                None,
            )

        self._all_messages = [dict(m) for m in (messages or [])]

        total_words = sum(
            len((m.get("content") or "").split())
            for m in self._all_messages
        )

        self._subtitle_lbl.setText(
            f"Всего ходов: {len(self._all_messages)} · "
            f"Общий объём: {total_words:,} слов".replace(",", " ")
        )

        self._rebuild_filter(
            preferred_id=preferred_id,
            preferred_index=preferred_index,
            follow_tail=was_following_tail,
        )

        last_id = (
            self._all_messages[-1].get("id")
            if self._all_messages else None
        )

        print(
            f"[RP History Dialog] Обновлено: "
            f"{len(self._all_messages)} сообщений; "
            f"последний ID={last_id}; "
            f"следование за концом={was_following_tail}"
        )

    def update_streamed_message(self, content: str) -> None:
        """Обновляет последнюю реплику без перестройки всей истории."""

        content = (content or "").strip()
        if not content:
            return

        was_following_tail = (
                bool(self._filtered)
                and self._list.currentRow() == len(self._filtered) - 1
        )

        # При регенерации обновляем уже существующий ответ.
        # При обычной генерации создаём временную карточку ассистента.
        if (
                self._all_messages
                and self._all_messages[-1].get("role") == "assistant"
        ):
            msg = self._all_messages[-1]
        else:
            msg = {
                "id": None,
                "parent_id": (
                    self._all_messages[-1].get("id")
                    if self._all_messages else None
                ),
                "role": "assistant",
                "content": "",
                "thinking": "",
                "inserted_at": None,
            }
            self._all_messages.append(msg)

        msg["content"] = content

        display_index = len(self._all_messages)
        role_val = self._active_filter_key()
        query = self._search.text().strip().lower()

        role = msg.get("role", "assistant")
        text_content = msg.get("content") or ""
        thinking = msg.get("thinking") or ""

        matches = True

        if role_val == "user" and role != "user":
            matches = False
        elif role_val == "assistant" and role != "assistant":
            matches = False
        elif role_val == "thinking" and not thinking.strip():
            matches = False

        if query and query not in text_content.lower() and query not in thinking.lower():
            matches = False

        # Ищем карточку последнего сообщения в текущем фильтре.
        row = next(
            (
                i for i, (index, _) in enumerate(self._filtered)
                if index == display_index
            ),
            None,
        )

        if matches:
            if row is None:
                item = QListWidgetItem()
                self._list.addItem(item)
                self._filtered.append((display_index, msg))
                row = len(self._filtered) - 1
            else:
                self._filtered[row] = (display_index, msg)
                item = self._list.item(row)

            # Перерисовываем только одну карточку.
            old_widget = self._list.itemWidget(item)
            if old_widget:
                old_widget.deleteLater()

            card = _TurnCardWidget(display_index, msg, self._list)
            item.setSizeHint(
                QSize(0, max(68, card.sizeHint().height()))
            )
            self._list.setItemWidget(item, card)

            if was_following_tail or self._current_msg is msg:
                self._list.setCurrentRow(row)
                self._on_row_selected(row)

        else:
            # Если обновлённая реплика больше не подходит под фильтр,
            # убираем только её карточку.
            if row is not None:
                item = self._list.item(row)
                old_widget = self._list.itemWidget(item)

                self._list.takeItem(row)
                self._filtered.pop(row)

                if old_widget:
                    old_widget.deleteLater()

            if not self._filtered:
                self._current_msg = None
                self._viewer.clear()
                self._meta_lbl.setText("Ничего не найдено")

            elif was_following_tail:
                last_row = len(self._filtered) - 1
                self._list.setCurrentRow(last_row)
                self._on_row_selected(last_row)

        self._shown_lbl.setText(
            f"Показано: {len(self._filtered)} из {len(self._all_messages)}"
        )
