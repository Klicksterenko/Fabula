from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QTimer, Qt
from PySide6.QtWidgets import QLabel, QWidget


class FontSizeOverlay(QLabel):
    """Плавающая плашка с текущим размером шрифта."""

    _HIDE_DELAY_MS = 900
    _FADE_MS = 180

    def __init__(self, parent: QWidget) -> None:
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
        self.setText(f"{point_size} pt")
        self._reposition()
        self.show()
        self.raise_()
        self._fade.stop()
        self.setWindowOpacity(1.0)
        self._hide_timer.start()

    def reposition(self) -> None:
        if self.isVisible():
            self._reposition()

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        x = (parent.width() - self.width()) // 2
        self.move(QPoint(max(8, x), 14))
