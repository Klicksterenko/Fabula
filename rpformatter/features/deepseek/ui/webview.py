from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget

from rpformatter.app.theme import CHAT_QSS

from ..domain.resources import js_dir, regenerate_template_path
from ..services.bridge_installer import install_bridge
from ..services.js_loader import JsLoader
from ..services.regenerate_clicker import RegenerateClicker
from ..services.text_sender import TextSender
from ..services.web_profile import create_deepseek_profile
from ..services.world_state_bridge import WorldStateBridge


class DeepSeekWebContainer(QWidget):
    """Встроенный WebView для DeepSeek с persistent-профилем.

    Склейка: профиль + мост + JS-инъекции + сервисы отправки/регенерации.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._last_url: QUrl | None = None
        self._web_font_size_px = 18

        profile = create_deepseek_profile(self)
        page = QWebEnginePage(profile, self)

        self.web_view = QWebEngineView(self)
        self.web_view.setPage(page)
        self.web_view.setMinimumHeight(280)
        self.web_view.setZoomFactor(1.25)

        self._bridge = WorldStateBridge()
        self._channel = QWebChannel()
        self._channel.registerObject("pythonBridge", self._bridge)
        self.web_view.page().setWebChannel(self._channel)

        # Публичное имя — им пользуются снаружи
        self.world_state_bridge = self._bridge

        self._js_loader = JsLoader(js_dir())
        self._text_sender = TextSender(self.web_view, self._js_loader)
        self._regenerate = RegenerateClicker(
            self.web_view, regenerate_template_path()
        )

        self.web_view.loadFinished.connect(self._on_page_loaded)

        web_frame = QWidget()
        web_frame.setObjectName("rp_webview_frame")
        web_frame.setStyleSheet(CHAT_QSS)
        wf_layout = QVBoxLayout(web_frame)
        wf_layout.setContentsMargins(0, 0, 0, 0)
        wf_layout.setSpacing(0)
        wf_layout.addWidget(self.web_view)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(web_frame, stretch=1)

    # ------------------------------ жизненный цикл страницы

    def _on_page_loaded(self, ok: bool) -> None:
        if not ok:
            return
        install_bridge(self.web_view)
        self._inject_scripts()
        self._apply_web_font_size()

    def _inject_scripts(self) -> None:
        for script in self._js_loader.load_all():
            self.web_view.page().runJavaScript(script)

    # ------------------------------ публичный API

    def navigate(self, url: str | QUrl) -> None:
        qurl = QUrl(url) if not isinstance(url, QUrl) else url
        if qurl.isEmpty():
            return
        self._last_url = qurl
        self.web_view.load(qurl)

    def apply_preferences(self, prefs) -> None:
        self.web_view.setZoomFactor(prefs.deepseek_zoom)
        self._web_font_size_px = prefs.deepseek_font_size_px
        self._apply_web_font_size()

    def send_text(self, text: str, callback=None) -> None:
        self._text_sender.send(text, callback)

    def regenerate_response(self, callback=None) -> None:
        self._regenerate.regenerate(callback)

    def open_devtools(self) -> None:
        self._dev_tools_window = QMainWindow()
        self._dev_tools_view = QWebEngineView()
        self.web_view.page().setDevToolsPage(self._dev_tools_view.page())
        self._dev_tools_window.setCentralWidget(self._dev_tools_view)
        self._dev_tools_window.setWindowTitle("Web Inspector")
        self._dev_tools_window.resize(800, 600)
        self._dev_tools_window.setAttribute(
            Qt.WidgetAttribute.WA_DeleteOnClose, False
        )
        self._dev_tools_window.show()

    # ------------------------------ внутреннее

    def _apply_web_font_size(self) -> None:
        js = (
            "document.documentElement.style.setProperty("
            f"'--custom-font-size', '{self._web_font_size_px}px');"
        )
        self.web_view.page().runJavaScript(js)