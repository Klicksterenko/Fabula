"""Поиск и клик по иконке регенерации через OpenCV.

DeepSeek не предоставляет API для перегенерации ответа — есть только
кнопка в интерфейсе. Кнопку нужно найти на скриншоте страницы и
кликнуть по ней. Для поиска используется OpenCV: рендерится текущее
состояние WebView, из него вырезается область, на которой ищется
шаблон иконки.

Поиск многомасштабный: страница может быть с разным зумом, поэтому
шаблон масштабируется в диапазоне 0.5×–2.0× с шагом 0.05 и для
каждого масштаба считается коэффициент совпадения. Побеждает масштаб
с максимальным коэффициентом.

Если лучший коэффициент ниже порога
:data:`_MATCH_THRESHOLD` — считается, что кнопка не найдена.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import mouse
import numpy as np
from PySide6.QtCore import QPoint, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWebEngineWidgets import QWebEngineView

_MATCH_THRESHOLD = 0.7
"""Минимальный коэффициент совпадения для клика.

Слишком низкий порог даст ложные срабатывания (клик по чему угодно,
похожему на иконку), слишком высокий — не найдёт кнопку при лёгких
изменениях рендеринга. 0.7 — эмпирическое значение, подобранное
под конкретную иконку DeepSeek.
"""

_SCALES = np.arange(0.5, 2.0, 0.05)
"""Диапазон масштабов шаблона для многомасштабного поиска."""


class RegenerateClicker:
    """Ищет иконку регенерации через OpenCV и кликает по ней.

    Класс содержит один публичный метод :meth:`regenerate`. Он
    выполняется асинхронно: сначала небольшая пауза, чтобы страница
    успела дорисоваться, потом прокрутка вниз (кнопка регенерации
    обычно у нижнего сообщения), потом собственно поиск и клик.
    """

    def __init__(self, web_view: QWebEngineView, template_path: Path) -> None:
        """Создаёт кликер.

        Args:
            web_view: Виджет WebView с открытым чатом DeepSeek.
            template_path: Путь к PNG-шаблону иконки регенерации.
                Обычно
                :func:`~rpformatter.features.deepseek.domain.resources.regenerate_template_path`.
        """
        self._web_view = web_view
        self._template_path = template_path

    def regenerate(self, callback=None) -> None:
        """Запускает процесс поиска и клика по иконке регенерации.

        Порядок действий:

        1. Пауза 200 мс — даём странице дорисоваться.
        2. Прокрутка в самый низ, где обычно находится иконка.
        3. Через 50 мс — поиск шаблона и клик.

        Args:
            callback: Функция ``callback(success: bool)``. Вызывается
                по завершении, с ``True`` при успешном клике и
                ``False`` во всех остальных случаях.
        """
        QTest.qWait(200)
        mouse.wheel(-10000)
        QTimer.singleShot(50, lambda: self._find_and_click(callback))

    def _find_and_click(self, callback=None) -> None:
        """Делает скриншот, ищет шаблон и кликает по найденной позиции.

        Все ошибки (не удалось сделать скриншот, шаблон не читается,
        совпадение ниже порога) приводят к ``callback(False)`` без
        исключений. Так вызывающий код может игнорировать неудачу,
        не заботясь об обёртке try/except.

        Args:
            callback: Функция обратного вызова или ``None``.
        """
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
        # Отводим курсор в сторону, чтобы не нависал над кнопкой и
        # не мешал последующим операциям.
        QTest.mouseMove(self._web_view, QPoint(center_x - 200, center_y), delay=2)
        self._report(callback, True)

    @staticmethod
    def _pixmap_to_bgr(pixmap) -> np.ndarray:
        """Конвертирует :class:`~PySide6.QtGui.QPixmap` в BGR-массив OpenCV.

        QPixmap хранит RGBA-пиксели, OpenCV работает с BGR. Преобразование
        идёт напрямую через буфер изображения без промежуточных копий
        через диск.

        Args:
            pixmap: Изображение для конвертации.

        Returns:
            Массив формы ``(height, width, 3)`` в порядке BGR.
        """
        img = pixmap.toImage()
        width, height = img.width(), img.height()
        ptr = img.constBits()
        arr = np.array(ptr).reshape(height, width, 4)
        return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)

    @staticmethod
    def _match(frame: np.ndarray, template: np.ndarray):
        """Ищет шаблон в кадре при нескольких масштабах.

        Для каждого масштаба из :data:`_SCALES` шаблон ресайзится,
        и через :func:`cv2.matchTemplate` с методом ``TM_CCOEFF_NORMED``
        считается коэффициент совпадения. Побеждает масштаб с
        максимальным коэффициентом.

        Слишком крупные масштабы (когда шаблон больше кадра) пропускаются.

        Args:
            frame: Изображение страницы в формате BGR.
            template: Шаблон иконки.

        Returns:
            Кортеж ``(best_val, best_loc, (best_h, best_w))``:

            - ``best_val`` — лучший коэффициент совпадения,
            - ``best_loc`` — координаты верхнего левого угла найденной
              области,
            - ``(best_h, best_w)`` — размеры шаблона в лучшем масштабе.

            Если ни одного масштаба не удалось проверить,
            ``best_val`` равен ``-1.0``, ``best_loc`` — ``None``.
        """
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
        """Вызывает callback, если он есть.

        Args:
            callback: Функция обратного вызова или ``None``.
            success: Результат операции.
        """
        if callback:
            callback(success)
