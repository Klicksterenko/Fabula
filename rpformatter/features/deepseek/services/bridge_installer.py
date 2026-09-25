from __future__ import annotations

from PySide6.QtWebEngineWidgets import QWebEngineView


_INSTALL_SCRIPT = r"""
(function() {
    window.__rpWorldStateQueue = window.__rpWorldStateQueue || [];
    window.__rpWorldStateReady = false;

    window.rpProcessWorldState = function(metaContent) {
        if (window.__rpWorldStateReady && window.pythonBridge) {
            window.pythonBridge.postMessage(JSON.stringify({
                type: 'worldStateUpdate',
                content: metaContent
            }));
        } else {
            window.__rpWorldStateQueue.push(metaContent);
        }
    };

    function initChannel() {
        new QWebChannel(qt.webChannelTransport, function(channel) {
            window.pythonBridge = channel.objects.pythonBridge;
            window.__rpWorldStateReady = true;
            console.log('[RP] pythonBridge готов');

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
"""


def install_bridge(web_view: QWebEngineView) -> None:
    """Устанавливает ``window.rpProcessWorldState`` и очередь сообщений.

    Должно вызываться ДО инъекции ``meta_parser.js``.
    """
    web_view.page().runJavaScript(_INSTALL_SCRIPT)