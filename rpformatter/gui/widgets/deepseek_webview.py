from __future__ import annotations

import os
import sys
from pathlib import Path

import cv2
import mouse
import numpy as np
from PySide6.QtCore import QStandardPaths, QUrl, Qt, QTimer, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWidgets import QVBoxLayout, QWidget, QMainWindow
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView

from rpformatter.gui.theme import CHAT_QSS
from rpformatter.gui.widgets.world_state_bridge import WorldStateBridge


class DeepSeekWebContainer(QWidget):
    """
    DeepSeek embedded webview with a persistent profile.
    Теперь отслеживает обновления мета-блока в реальном времени.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._last_url: QUrl | None = None
        self._last_date_time = ""

        root = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)) / "RPFormatter" / "webengine"
        root.mkdir(parents=True, exist_ok=True)

        profile = QWebEngineProfile("rpformatter_deepseek", self)
        profile.setPersistentStoragePath(str(root / "storage"))
        profile.setCachePath(str(root / "cache"))
        profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies)

        settings = profile.settings()
        settings.setAttribute(QWebEngineSettings.JavascriptCanAccessClipboard, True)

        page = QWebEnginePage(profile, self)
        self.web_view = QWebEngineView(self)
        self.web_view.setPage(page)
        self.web_view.setMinimumHeight(280)
        self.web_view.setZoomFactor(1.25)

        self._bridge = WorldStateBridge()
        self._channel = QWebChannel()
        self._channel.registerObject("pythonBridge", self._bridge)
        self.web_view.page().setWebChannel(self._channel)

        self.world_state_bridge = self._bridge

        self._web_font_size_px = 18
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

    def _on_page_loaded(self, ok: bool):
        if not ok:
            return
        self._install_python_bridge_handler()  # 1. сначала мост
        self._inject_scripts(True)  # 2. потом meta_parser.js и остальные
        self.open_devtools()

    def _inject_scripts(self, ok: bool):
        if not ok:
            return

        for file_name in os.listdir('public/js'):
            js_file = self._get_js_content(file_name)
            if js_file:
                self.web_view.page().runJavaScript(js_file)
        self._apply_web_font_size()

    def _install_python_bridge_handler(self) -> None:
        """Инициализирует QWebChannel и window.rpProcessWorldState.
        Вызывать ДО инъекции meta_parser.js."""
        self.web_view.page().runJavaScript("""
            (function() {
                // --- 1. Готовим очередь и синхронный entry-point ---
                window.__rpWorldStateQueue = window.__rpWorldStateQueue || [];
                window.__rpWorldStateReady = false;

                window.rpProcessWorldState = function(metaContent) {
                    if (window.__rpWorldStateReady && window.pythonBridge) {
                        window.pythonBridge.postMessage(JSON.stringify({
                            type: 'worldStateUpdate',
                            content: metaContent
                        }));
                    } else {
                        // Канал ещё не готов — копим
                        window.__rpWorldStateQueue.push(metaContent);
                    }
                };

                // --- 2. Функция инициализации канала ---
                function initChannel() {
                    new QWebChannel(qt.webChannelTransport, function(channel) {
                        window.pythonBridge = channel.objects.pythonBridge;
                        window.__rpWorldStateReady = true;
                        console.log('[RP] pythonBridge готов');

                        // Дренируем накопленное
                        const q = window.__rpWorldStateQueue;
                        window.__rpWorldStateQueue = [];
                        q.forEach(m => {
                            window.pythonBridge.postMessage(JSON.stringify({
                                type: 'worldStateUpdate',
                                content: m
                            }));
                        });
                        if (q.length) console.log('[RP] отправлено отложенных:', q.length);
                    });
                }

                // --- 3. Грузим qwebchannel.js, если ещё не загружен ---
                if (typeof QWebChannel !== 'undefined') {
                    initChannel();
                } else {
                    const s = document.createElement('script');
                    s.src = 'qrc:///qtwebchannel/qwebchannel.js';
                    s.onload = initChannel;
                    s.onerror = () => console.error('[RP] qwebchannel.js не загрузился');
                    document.head.appendChild(s);
                }
            })();
        """)

    def _get_js_content(self, filename: str) -> str:
        js_path = Path('public/js') / filename
        try:
            with open(js_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            print(f"[DeepSeek] JS file not found: {js_path}")
            return ""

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

    def _apply_web_font_size(self) -> None:
        js = f"document.documentElement.style.setProperty('--custom-font-size', '{self._web_font_size_px}px');"
        self.web_view.page().runJavaScript(js)

    def regenerate_response(self, callback=None):
        def do_regenerate():
            QTest.qWait(200)
            mouse.wheel(-10000)
            QTimer.singleShot(50, lambda: self._find_and_click_regenerate(callback))

        do_regenerate()

    def _find_and_click_regenerate(self, callback=None):
        def on_screenshot_taken(pixmap):
            if pixmap.isNull():
                if callback: callback(False)
                return

            img = pixmap.toImage()
            width, height = img.width(), img.height()
            ptr = img.constBits()
            arr = np.array(ptr).reshape(height, width, 4)
            frame = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)

            template_path = str(self.resource_path('public/opencv/void-reset.png').absolute())
            template = cv2.imread(template_path, cv2.IMREAD_COLOR)

            if template is None:
                if callback: callback(False)
                return

            scales = np.arange(0.5, 2.0, 0.05)
            best_val = -1.0
            best_loc = None
            best_h, best_w = template.shape[:2]

            for scale in scales:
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
                    best_h, best_w = new_h, new_w

            if best_val >= 0.7:
                center_x = best_loc[0] + best_w // 2
                center_y = best_loc[1] + best_h // 2
                QTest.mouseMove(self.web_view, QPoint(center_x, center_y))
                mouse.click()
                QTest.mouseMove(self.web_view, QPoint(center_x - 200, center_y), delay=2)
                if callback: callback(True)
            else:
                if callback: callback(False)

        pixmap = self.web_view.grab()
        on_screenshot_taken(pixmap)

    def resource_path(self, relative_path: str) -> Path:
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            base = Path(sys._MEIPASS)
        else:
            base = Path.cwd()
        return base / relative_path

    def open_devtools(self):
        self.dev_tools_window = QMainWindow()
        self.dev_tools_view = QWebEngineView()
        self.web_view.page().setDevToolsPage(self.dev_tools_view.page())
        self.dev_tools_window.setCentralWidget(self.dev_tools_view)
        self.dev_tools_window.setWindowTitle("Web Inspector")
        self.dev_tools_window.resize(800, 600)
        self.dev_tools_window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.dev_tools_window.show()

    def send_text(self, text: str, callback=None):
        js_code = self._get_js_content('send_text.js')
        if not js_code:
            if callback:
                callback(False)
            return

        escaped_text = __import__('json').dumps(text)
        full_js = js_code + f"\nsendMessageToDeepSeek({escaped_text});"

        # Авто-таймер + авто-регенирация при ошибке
        def with_retry():
            def check():
                self.web_view.page().runJavaScript("document.querySelector('.ds-markdown-paragraph, .fbb737a4') ? 'ok' : null", lambda result: self._handle_send_result(result, callback))

            QTimer.singleShot(800, check)

        self.web_view.page().runJavaScript(full_js, resultCallback=with_retry)
