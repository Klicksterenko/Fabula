"""Отправка текста из редактора в чат DeepSeek.

Тонкая обёртка над JS-хелпером ``send_text.js``: скрипт сам умеет
вставлять текст в поле ввода и нажимать кнопку «Отправить», а Python
только подгружает его с диска и передаёт параметром текст. Задача
модуля — корректно склеить скрипт и текст, а затем через задержку
проверить, что ответ появился.

Проверка ответа нужна, потому что DeepSeek может отказаться принимать
сообщение (например, при обрыве сети): в этом случае поле ввода
остаётся нетронутым, а сообщение об ошибке никуда не приходит.
Эвристика проста: если через 800 мс на странице есть характерный
селектор ответа — отправка прошла.
"""

from __future__ import annotations

import json

from PySide6.QtCore import QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView

from .js_loader import JsLoader

_RESPONSE_SELECTOR = (
    "document.querySelector('.ds-markdown-paragraph, .fbb737a4') ? 'ok' : null"
)
"""JS-выражение для проверки, появился ли ответ в чате.

Возвращает строку ``"ok"``, если на странице есть контейнер с
текстом ответа (Markdown-параграф или поле сообщения). Иначе —
``null``. Селекторы привязаны к вёрстке DeepSeek и могут устареть
при её изменении.
"""


class TextSender:
    """Отправляет текст в DeepSeek через JS-хелпер ``send_text.js``.

    Класс не хранит состояние: каждый вызов :meth:`send` — независимая
    операция. Параллельные отправки не поддерживаются: WebView
    выполняет JS-скрипты последовательно, и вторая отправка просто
    подождёт, пока отработает первая.
    """

    def __init__(self, web_view: QWebEngineView, js_loader: JsLoader) -> None:
        """Создаёт отправитель.

        Args:
            web_view: Виджет WebView с открытым чатом DeepSeek.
            js_loader: Загрузчик JS-скриптов, из которого берётся
                ``send_text.js``.
        """
        self._web_view = web_view
        self._js_loader = js_loader

    def send(self, text: str, callback=None) -> None:
        """Отправляет текст в чат.

        Загружает ``send_text.js``, дописывает вызов
        ``sendMessageToDeepSeek(<текст>)`` и выполняет всё в контексте
        страницы. Через 800 мс после выполнения проверяет, появился
        ли ответ, и вызывает ``callback`` с результатом.

        Если скрипт не найден, ``callback(False)`` вызывается сразу.

        Args:
            text: Текст для отправки. Экранируется через
                :func:`json.dumps`, поэтому любые кавычки и переводы
                строк безопасны.
            callback: Функция ``callback(success: bool)``. Если ``None``,
                результат никак не сообщается.
        """
        js_code = self._js_loader.load("send_text.js")
        if not js_code:
            if callback:
                callback(False)
            return

        escaped = json.dumps(text)
        full_js = f"{js_code}\nsendMessageToDeepSeek({escaped});"

        def verify() -> None:
            self._web_view.page().runJavaScript(
                _RESPONSE_SELECTOR,
                lambda result: self._finish(result, callback),
            )

        self._web_view.page().runJavaScript(
            full_js,
            resultCallback=lambda _result: QTimer.singleShot(800, verify),
        )

    @staticmethod
    def _finish(result, callback) -> None:
        """Обрабатывает результат проверки ответа.

        Args:
            result: Строка ``"ok"`` или ``None`` от JS-селектора.
            callback: Функция обратного вызова или ``None``.
        """
        if callback:
            callback(result == "ok")
