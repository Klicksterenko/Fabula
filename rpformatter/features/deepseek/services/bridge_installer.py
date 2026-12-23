"""Установка JS-моста в контекст страницы DeepSeek.

Мост — это пара «Python-объект в QWebChannel» + «JS-обёртка, которая
умеет с ним говорить». Python-объект регистрирует
:class:`~rpformatter.features.deepseek.ui.webview.DeepSeekWebContainer`
при создании. JS-обёртку ставит этот модуль: он выполняет
:data:`_INSTALL_SCRIPT` на странице, и с этого момента в JS доступна
функция ``window.rpProcessWorldState``.

Порядок обязателен: установка моста должна произойти **до** инъекции
``meta_parser.js``. Иначе парсер начнёт вызывать несуществующую
функцию, а JS-обёртка будет ждать её появления.

Если ``QWebChannel`` ещё не загрузился к моменту установки, скрипт
сам подгрузит ``qwebchannel.js`` из ресурсов Qt и инициализирует
канал после загрузки. Очередь ``window.__rpWorldStateQueue`` копит
сообщения, отправленные до готовности канала, и сливает их после.
"""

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

            if (window.__rpLastHistoryPayload) {
                const hist = window.__rpLastHistoryPayload;
                window.__rpLastHistoryPayload = null;
                window.pythonBridge.postMessage(JSON.stringify({
                    type: 'chatHistoryUpdate',
                    content: hist
                }));
                console.log('[RP History] Отправлено при старте моста:', hist.messages.length, 'сообщ.');
            }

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
"""JS-скрипт, устанавливающий ``window.rpProcessWorldState`` и очередь.

Скрипт идемпотентен: повторный запуск не сломает уже установленный
канал, но пересоздаст очередь. На практике ``install_bridge``
вызывается один раз на загрузку страницы.
"""


def install_bridge(web_view: QWebEngineView) -> None:
    """Устанавливает JS-мост на загруженной странице.

    Выполняет :data:`_INSTALL_SCRIPT` в контексте страницы. Ничего не
    возвращает и не ждёт ответа: скрипт синхронный и не создаёт
    наблюдаемых побочных эффектов на стороне Python.

    Должно вызываться **до** инъекции ``meta_parser.js``. В
    :class:`~rpformatter.features.deepseek.ui.webview.DeepSeekWebContainer`
    это гарантируется порядком вызовов в
    ``_on_page_loaded``: сначала ``install_bridge``, потом
    ``_inject_scripts``.

    Args:
        web_view: Виджет WebView, на странице которого ставится мост.
    """
    web_view.page().runJavaScript(_INSTALL_SCRIPT)
