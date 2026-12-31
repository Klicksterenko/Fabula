"""Окно «Что нового»: заметки релизов с поддержкой Markdown."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from PySide6.QtGui import QColor, QFontDatabase, QIcon, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextFormat, QFont
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QPushButton,
    QTextBrowser, QVBoxLayout, QWidget,
)

from rpformatter.app.theme.qss import WHATS_NEW_DIALOG_QSS
from rpformatter.core.updates import ReleaseNotes


_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[4]))
_ICON = _ROOT / "public" / "theater.ico"
_SERIF = _ROOT / "public" / "fonts" / "Ysabeau-Regular.ttf"
_DATE = re.compile(r"\d\d\.\d\d\.\d{4}")


def _section(note: ReleaseNotes) -> str:
    # у релиза свой заголовок «Fabula vX»: убираем, чтобы не дублировать версию
    body = re.sub(r"\A#{1,2} .*(?:v|\s)\d+\.\d+.*\n+", "", note.body)
    body = re.sub(r"~(?=\d)", "≈", body)  # иначе Qt читает «~…~» как зачёркивание
    # «**Название пункта**» и описание под ним: переносим на разные строки
    body = re.sub(r"(?m)^(\s*[-*] \*\*.+?\*\*)[ \t]*\n(?=[ \t]+\S)", r"\1\\\n", body)
    return f"## Версия {note.version}\n\n{note.date}\n\n{body or 'Без описания.'}"


def _typeset(view: QTextBrowser) -> None:
    """Ровная шкала кеглей и компактные отступы между блоками."""
    block = view.document().begin()
    while block.isValid():
        level = block.blockFormat().headingLevel()
        is_date = bool(_DATE.fullmatch(block.text()))
        cursor = QTextCursor(block)

        spacing = QTextBlockFormat()
        spacing.setLineHeight(135, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        spacing.setTopMargin({0: 0, 1: 10, 2: 6}.get(level, 10))
        spacing.setBottomMargin(4 if level else 8)
        cursor.mergeBlockFormat(spacing)

        if level or is_date:
            chars = QTextCharFormat()
            size = 12 if is_date else {1: 22, 2: 20}.get(level, 16)
            if level:
                chars.setFontFamilies(["Ysabeau", "Georgia"])
                chars.setFontWeight(QFont.Weight.Normal)

            # Главное: убираем конфликтующие свойства, иначе Qt
            # игнорирует FontPixelSize и сбрасывает размер к 14px из QSS
            chars.clearProperty(QTextFormat.Property.FontSizeAdjustment)
            chars.clearProperty(QTextFormat.Property.FontPointSize)
            chars.setProperty(QTextFormat.Property.FontPixelSize, size)

            chars.setForeground(QColor("#80808a" if is_date else "#ffffff"))
            cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            cursor.mergeCharFormat(chars)

        # `код`: без этого Qt берёт Courier крупнее остального текста
        code, it = [], block.begin()
        while not it.atEnd():
            part = it.fragment()
            if part.charFormat().fontFixedPitch():
                code.append((part.position(), part.length()))
            it += 1
        for start, length in code:
            mono = QTextCharFormat()
            mono.setFontFamilies(["Cascadia Mono", "Consolas"])
            mono.clearProperty(QTextFormat.Property.FontSizeAdjustment)
            mono.clearProperty(QTextFormat.Property.FontPointSize)
            mono.setProperty(QTextFormat.Property.FontPixelSize, 13)
            mono.setForeground(QColor("#ffffff"))
            mono.setBackground(QColor("#26262c"))
            cursor.setPosition(start)
            cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.mergeCharFormat(mono)

        block = block.next()


class WhatsNewDialog(QDialog):
    """Слева версии (новые сверху, листаются стрелками), справа описание выбранной."""

    def __init__(self, notes: list[ReleaseNotes], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("WhatsNewDialog")
        self.setWindowTitle("Что нового в Fabula")
        self.resize(820, 620)
        self.setWindowIcon(QIcon(str(_ICON)))
        QFontDatabase.addApplicationFont(str(_SERIF))
        self.setStyleSheet(WHATS_NEW_DIALOG_QSS)

        several = len(notes) > 1
        self._pages = [_section(n) for n in notes]
        labels = [f"Версия {n.version}\n{n.date}" for n in notes]
        if several:
            self._pages.insert(0, "\n\n---\n\n".join(self._pages))
            labels.insert(0, f"Все изменения\nрелизов: {len(notes)}")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # шапка: маски под лучом прожектора
        stage = QFrame()
        stage.setObjectName("WhatsNewStage")
        head = QHBoxLayout(stage)
        head.setContentsMargins(24, 18, 24, 18)
        head.setSpacing(18)
        masks = QLabel()
        masks.setPixmap(QIcon(str(_ICON)).pixmap(72, 72))
        head.addWidget(masks)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addStretch(1)
        span = f"Версии {notes[-1].version} – {notes[0].version}" if several else f"Версия {notes[0].version}"
        for name, text in (("WhatsNewTitle", "Новый акт Fabula"), ("WhatsNewSpan", span)):
            label = QLabel(text)
            label.setObjectName(name)
            titles.addWidget(label)
        titles.addStretch(1)
        head.addLayout(titles, 1)
        outer.addWidget(stage)

        root = QHBoxLayout()
        root.setSpacing(0)
        outer.addLayout(root, 1)

        self._list = QListWidget()
        self._list.setObjectName("WhatsNewVersions")
        self._list.setFixedWidth(184)
        self._list.addItems(labels)
        self._list.setVisible(several)
        root.addWidget(self._list)

        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 14)
        column.setSpacing(10)
        self._view = QTextBrowser()
        self._view.setObjectName("WhatsNewText")
        self._view.setOpenExternalLinks(True)
        self._view.document().setDocumentMargin(24)
        column.addWidget(self._view, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(24, 0, 16, 0)
        footer.addStretch(1)
        close = QPushButton("Продолжить")
        close.setObjectName("PrimaryButton")
        close.setDefault(True)
        close.clicked.connect(self.accept)
        footer.addWidget(close)
        column.addLayout(footer)
        root.addLayout(column, 1)

        self._list.currentRowChanged.connect(self._show)
        self._list.setCurrentRow(0)

    def _show(self, row: int) -> None:
        self._view.document().setMarkdown(self._pages[row])
        _typeset(self._view)
        self._view.verticalScrollBar().setValue(0)


if __name__ == "__main__":  # предпросмотр без сети
    import sys

    from PySide6.QtWidgets import QApplication

    from rpformatter.app.theme import apply_dark_theme
    from rpformatter.core.updates import ReleaseNotes

    app = QApplication(sys.argv)
    apply_dark_theme(app)

    demo = [
        ReleaseNotes(
            "1.1.2",
            "31.12.2026",
            "## Fabula v1.1.2\n\n"
            "В этом обновлении Fabula научилась показывать, что изменилось после установки новой версии.\n\n"
            "### ✨ Что нового\n\n"
            "- **Окно «Что нового»**\n"
            "  После обновления приложение показывает список изменений.\n\n"
            "- **Удобная навигация по версиям**\n"
            "  Слева от текста отображается список версий с датами.\n\n"
            "### 🎨 Что улучшено\n\n"
            "- **Оформление окна**\n"
            "  Заголовки версий и даты больше не прижаты друг к другу.\n\n"
            "### 🔄 Автообновление\n\n"
            "Если у вас установлена версия **1.1.0** или **1.1.1**, приложение само предложит обновиться до **1.1.2**.",
        ),
        ReleaseNotes(
            "1.1.1",
            "30.12.2026",
            "Исправлена регенерация ответов и обновление истории чата.",
        ),
    ]
    WhatsNewDialog(demo).exec()
