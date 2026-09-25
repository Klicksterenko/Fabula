from __future__ import annotations

import json

from PySide6.QtCore import QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView

from .js_loader import JsLoader

_RESPONSE_SELECTOR = (
    "document.querySelector('.ds-markdown-paragraph, .fbb737a4') ? 'ok' : null"
)


class TextSender:
    """Отправляет текст в DeepSeek через JS-хелпер ``send_text.js``."""

    def __init__(self, web_view: QWebEngineView, js_loader: JsLoader) -> None:
        self._web_view = web_view
        self._js_loader = js_loader

    def send(self, text: str, callback=None) -> None:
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
        if callback:
            callback(result == "ok")
