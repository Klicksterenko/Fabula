from __future__ import annotations

from pathlib import Path

import cv2
import mouse
import numpy as np
from PySide6.QtCore import QPoint, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWebEngineWidgets import QWebEngineView


_MATCH_THRESHOLD = 0.7
_SCALES = np.arange(0.5, 2.0, 0.05)


class RegenerateClicker:
    """Ищет иконку регенерации через OpenCV и кликает по ней."""

    def __init__(self, web_view: QWebEngineView, template_path: Path) -> None:
        self._web_view = web_view
        self._template_path = template_path

    def regenerate(self, callback=None) -> None:
        QTest.qWait(200)
        mouse.wheel(-10000)
        QTimer.singleShot(50, lambda: self._find_and_click(callback))

    def _find_and_click(self, callback=None) -> None:
        pixmap = self._web_view.grab()
        if pixmap.isNull():
            self._report(callback, False)
            return

        frame = self._pixmap_to_bgr(pixmap)
        template = cv2.imread(str(self._template_path), cv2.IMREAD_COLOR)
        if template is None:
            self._report(callback, False)
            return

        best_val, best_loc, (best_h, best_w) = self._match(frame, template)
        if best_val < _MATCH_THRESHOLD or best_loc is None:
            self._report(callback, False)
            return

        center_x = best_loc[0] + best_w // 2
        center_y = best_loc[1] + best_h // 2
        QTest.mouseMove(self._web_view, QPoint(center_x, center_y))
        mouse.click()
        QTest.mouseMove(self._web_view, QPoint(center_x - 200, center_y), delay=2)
        self._report(callback, True)

    @staticmethod
    def _pixmap_to_bgr(pixmap) -> np.ndarray:
        img = pixmap.toImage()
        width, height = img.width(), img.height()
        ptr = img.constBits()
        arr = np.array(ptr).reshape(height, width, 4)
        return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)

    @staticmethod
    def _match(frame: np.ndarray, template: np.ndarray):
        best_val = -1.0
        best_loc = None
        best_size = template.shape[:2]

        for scale in _SCALES:
            new_w = int(template.shape[1] * scale)
            new_h = int(template.shape[0] * scale)
            if new_w > frame.shape[1] or new_h > frame.shape[0]:
                continue

            resized = cv2.resize(template, (new_w, new_h))
            result = cv2.matchTemplate(frame, resized, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            if max_val > best_val:
                best_val = max_val
                best_loc = max_loc
                best_size = (new_h, new_w)

        return best_val, best_loc, best_size

    @staticmethod
    def _report(callback, success: bool) -> None:
        if callback:
            callback(success)