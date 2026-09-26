"""Плавающая плашка с текущим размером шрифта.

Показывается на секунду при изменении размера через
:kbd:`Ctrl+Wheel`. Плашка рисуется поверх редактора, центрируется по
горизонтали и отступает от верхнего края на 14 px. Появление и
скрытие — не анимационные, но у плашки есть затухание через
:class:`~PySide6.QtCore.QPropertyAnimation`, которое могло бы быть
задействовано в будущем (сейчас только сбрасывается).

Модуль — часть виджета редактора: он используется только
:class:`~rpformatter.features.editor.ui.widgets.smart_text_edit.editor.SmartTextEdit`.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QTimer, Qt
from PySide6.QtWidgets import QLabel, QWidget


class FontSizeOverlay(QLabel):
    """Плавающая плашка с текущим размером шрифта.

    Плашка живёт как дочерний виджет редактора и показывается только
    на короткое время после изменения размера. Скрывается по таймеру
    :attr:`_HIDE_DELAY_MS` миллисекунд после показа.

    Логика позиционирования пересчитывается при каждом показе:
    редактор мог измениться в размере, а плашка должна оставаться
    по центру.
    """

    _HIDE_DELAY_MS = 900
    _FADE_MS = 180

    def __init__(self, parent: QWidget) -> None:
        """Создаёт плашку в родительском виджете.

        Изначально плашка скрыта. Стили заданы inline, глобальный
        QSS не переопределяет — так плашка выглядит одинаково
        независимо от темы редактора.

        Args:
            parent: Родительский виджет. Обычно
                :class:`SmartTextEdit`.
        """
        super().__init__(parent)
        self.setObjectName("rp_font_size_overlay")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            "background-color: rgba(20, 20, 20, 210);"
            "color: #f5f5f5;"
            "border: 1px solid #333333;"
            "border-radius: 8px;"
            "padding: 8px 16px;"
            "font-size: 14px;"
            "font-weight: 600;"
        )
        self.hide()

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(self._HIDE_DELAY_MS)
        self._hide_timer.timeout.connect(self.hide)

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(self._FADE_MS)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)

    def show_size(self, point_size: int) -> None:
        """Показывает плашку с указанным размером шрифта.

        Если плашка уже видна, таймер скрытия перезапускается — так
        быстрое изменение размера не мигает.

        Args:
            point_size: Размер шрифта в пунктах.
        """
        self.setText(f"{point_size} pt")
        self._reposition()
        self.show()
        self.raise_()
        self._fade.stop()
        self.setWindowOpacity(1.0)
        self._hide_timer.start()

    def reposition(self) -> None:
        """Пересчитывает позицию, если плашка видна.

        Вызывается редактором при изменении размера окна. Если
        плашка скрыта, ничего не делает — при показе она всё равно
        перепозиционируется.
        """
        if self.isVisible():
            self._reposition()

    def _reposition(self) -> None:
        """Ставит плашку по центру родительского виджета.

        Горизонтальный отступ — минимум 8 px от левого края: если
        родитель очень узкий, плашка не вылезет за границы.
        Вертикальный отступ — фиксированные 14 px от верхнего края.
        """
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        x = (parent.width() - self.width()) // 2
        self.move(QPoint(max(8, x), 14))
