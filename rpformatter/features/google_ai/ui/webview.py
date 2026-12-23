"""Встроенный WebView для Google AI Mode (контролёр канона и OOC)."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, QUrl
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from rpformatter.app.theme import CHAT_QSS

GOOGLE_AI_URL = "https://www.google.com/ai"


def create_google_ai_profile(parent: QObject | None = None) -> QWebEngineProfile:
    """Создаёт изолированный persistent-профиль для Google AI Mode."""
    base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    if not base:
        base = str(Path.home() / ".rpformatter")

    root = Path(base) / "RPFormatter" / "webengine_google_ai"
    storage = root / "storage"
    cache = root / "cache"
    storage.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)

    profile = QWebEngineProfile("rpformatter_google_ai", parent)
    profile.setPersistentStoragePath(str(storage))
    profile.setCachePath(str(cache))
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
    )

    settings = profile.settings()
    settings.setAttribute(QWebEngineSettings.JavascriptCanAccessClipboard, True)
    settings.setAttribute(QWebEngineSettings.ScrollAnimatorEnabled, False)
    return profile


class GoogleAIWebContainer(QWidget):
    """Встроенный браузер Google AI Mode с вставкой запросов из DeepSeek."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._loaded = False

        profile = create_google_ai_profile(self)
        page = QWebEnginePage(profile, self)

        self.web_view = QWebEngineView(self)
        self.web_view.setPage(page)
        self.web_view.setMinimumHeight(280)
        self.web_view.setZoomFactor(1.1)

        web_frame = QWidget(self)
        web_frame.setObjectName("rp_webview_frame")
        web_frame.setStyleSheet(CHAT_QSS)
        wf_layout = QVBoxLayout(web_frame)
        wf_layout.setContentsMargins(0, 0, 0, 0)
        wf_layout.setSpacing(0)
        wf_layout.addWidget(self.web_view, stretch=1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(web_frame, stretch=1)

    def ensure_loaded(self) -> None:
        """Ленивая загрузка при первом открытии вкладки или отправке текста."""
        if not self._loaded:
            self._loaded = True
            self.navigate_home()

    def navigate_home(self) -> None:
        self._loaded = True
        self.web_view.load(QUrl(GOOGLE_AI_URL))

    def insert_prompt(self, text: str) -> None:
        """Вставляет текст в поле ввода Google AI Mode (без автоотправки)."""
        self.ensure_loaded()
        payload = json.dumps(text, ensure_ascii=False)
        js = f"""
        (function() {{
            const text = {payload};
            const el = document.querySelector('textarea, div[contenteditable="true"], input[type="text"]');
            if (!el) return false;
            el.focus();
            if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') {{
                const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value')?.set
                            || Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                if (setter) setter.call(el, text);
                else el.value = text;
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            }} else {{
                el.innerText = text;
                el.dispatchEvent(new InputEvent('input', {{ bubbles: true, data: text }}));
            }}
            return true;
        }})();
        """
        self.web_view.page().runJavaScript(js)
