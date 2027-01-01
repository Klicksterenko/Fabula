(function () {
    'use strict';
    if (window.__rpHistoryInterceptorInstalled) return;
    window.__rpHistoryInterceptorInstalled = true;

    window.__rpLastHistoryPayload = null;
    window.__rpLastHistorySignature = '';

    function flushHistoryToPython() {
        if (!window.__rpLastHistoryPayload) return;
        if (window.pythonBridge && window.__rpWorldStateReady) {
            const payload = window.__rpLastHistoryPayload;
            window.__rpLastHistoryPayload = null;
            window.pythonBridge.postMessage(JSON.stringify({
                type: 'chatHistoryUpdate',
                content: payload
            }));
            console.log('[RP History] Отправлено в Python:', payload.messages.length, 'сообщ.');
        } else {
            setTimeout(flushHistoryToPython, 300);
        }
    }

    function parseMessageFields(m) {
        let content = '';
        let thinking = '';

        if (Array.isArray(m.fragments) && m.fragments.length > 0) {
            for (const frag of m.fragments) {
                if (!frag || typeof frag.content !== 'string') continue;
                const type = (frag.type || '').toUpperCase();
                if (type === 'THINK') {
                    thinking += (thinking ? '\n' : '') + frag.content;
                } else {
                    content += (content ? '\n' : '') + frag.content;
                }
            }
        } else {
            content = m.content || '';
            thinking = m.thinking_content || '';
        }

        return { content, thinking };
    }

    function extractActiveBranch(raw) {
        const bizData = raw?.data?.biz_data || raw?.biz_data || raw?.data || raw;
        const messages = bizData?.chat_messages;
        if (!Array.isArray(messages) || messages.length === 0) return null;

        const sessionId = bizData?.chat_session?.id || '';
        const currentMsgId = bizData?.chat_session?.current_message_id;

        const byId = new Map();
        for (const m of messages) {
            if (m && m.message_id != null) byId.set(m.message_id, m);
        }

        let branch = [];
        let cursor = currentMsgId ? byId.get(currentMsgId) : messages[messages.length - 1];
        const visited = new Set();

        while (cursor && !visited.has(cursor.message_id)) {
            visited.add(cursor.message_id);
            branch.push(cursor);
            cursor = cursor.parent_id != null ? byId.get(cursor.parent_id) : null;
        }
        branch.reverse();

        if (branch.length === 0) branch = messages;

        const normalized = branch.map(m => {
            const { content, thinking } = parseMessageFields(m);
            const rawRole = (m.role || '').toUpperCase();
            return {
                id: m.message_id,
                parent_id: m.parent_id ?? null,
                role: (rawRole === 'USER' || rawRole === 'REQUEST') ? 'user' : 'assistant',
                content,
                thinking,
                inserted_at: m.inserted_at || null
            };
        });

        return { session_id: sessionId, messages: normalized };
    }

    function getSessionIdFromUrl() {
        const m = location.pathname.match(/\/chat\/s\/([a-f0-9-]{36})/i);
        return m ? m[1] : '';
    }

    function makeHistorySignature(parsed) {
        if (!parsed || !parsed.messages.length) return '';
        const last = parsed.messages[parsed.messages.length - 1];
        return [
            parsed.session_id || '',
            parsed.messages.length,
            last.id ?? '',
            (last.content || '').length
        ].join(':');
    }

    function handleHistoryJson(data, sourceLabel, expectChange = false, retriesLeft = 0) {
        const parsed = extractActiveBranch(data);
        if (!parsed || parsed.messages.length === 0) return;
        if (!parsed.session_id) parsed.session_id = getSessionIdFromUrl();

        const sourceData = data?.data?.biz_data || data?.biz_data || data?.data || data;
        const rawMessages = Array.isArray(sourceData?.chat_messages)
            ? sourceData.chat_messages
            : [];

        const session = sourceData?.chat_session || {};
        const lastBranch = parsed.messages[parsed.messages.length - 1];

        console.log('[RP History Debug]', {
            source: sourceLabel,
            session_id: parsed.session_id,
            current_message_id: session.current_message_id ?? null,

            raw_count: rawMessages.length,
            branch_count: parsed.messages.length,

            raw_tail: rawMessages.slice(-3).map(m => ({
                id: m?.message_id ?? null,
                parent_id: m?.parent_id ?? null,
                role: m?.role ?? null
            })),

            branch_last: lastBranch ? {
                id: lastBranch.id,
                parent_id: lastBranch.parent_id,
                role: lastBranch.role,
                content_length: (lastBranch.content || '').length
            } : null
        });

        const sig = makeHistorySignature(parsed);

        // Если ждём изменения после генерации, но запись в IndexedDB ещё старая —
        // ретраим чтение, а не отправляем старую ветку в Python.
        if (expectChange && sig === window.__rpLastHistorySignature && retriesLeft > 0) {
            setTimeout(() => loadFromIndexedDB(retriesLeft - 1, true), 600);
            return;
        }

        window.__rpLastHistorySignature = sig;
        parsed.source = sourceLabel;
        console.log(`[RP History] Получено из ${sourceLabel}:`, parsed.messages.length, 'сообщ.');
        window.__rpLastHistoryPayload = parsed;

        flushHistoryToPython();
    }

    function loadFromIndexedDB(retries = 6, expectChange = false) {
        const sessionId = getSessionIdFromUrl();
        if (!sessionId || !window.indexedDB) return;

        try {
            const req = indexedDB.open('deepseek-chat');
            req.onsuccess = function (e) {
                const db = e.target.result;
                if (!db.objectStoreNames.contains('history-message')) {
                    db.close();
                    return;
                }
                const tx = db.transaction('history-message', 'readonly');
                const store = tx.objectStore('history-message');
                const getReq = store.get(sessionId);

                getReq.onsuccess = function (ev) {
                    const record = ev.target.result;
                    db.close();
                    if (!record || !record.data) {
                        if (retries > 0) {
                            setTimeout(() => loadFromIndexedDB(retries - 1, expectChange), 600);
                        }
                        return;
                    }
                    handleHistoryJson(record.data, 'IndexedDB', expectChange, retries);
                };
                getReq.onerror = function () { db.close(); };
            };
        } catch (err) {
            console.warn('[RP History] Ошибка чтения IndexedDB:', err);
        }
    }

    let _rpHistorySyncTimer = null;
    let _rpPendingExpectChange = false;
    let _rpLastPath = location.pathname;
    let _rpWasGenerating = false;
    let _rpObsCheckTimer = null;

    function _rpIsGenerating() {
        const btn = document.querySelector(
            'div[role="button"].ds-button--circle, ' +
            'div[role="button"][aria-label*="Stop" i], ' +
            'div[role="button"][aria-label*="Останов" i]'
        );
        return !!btn && btn.getAttribute('aria-disabled') !== 'true';
    }

    function _rpScheduleHistorySync(delay = 700, expectChange = true) {
        _rpPendingExpectChange = _rpPendingExpectChange || expectChange;
        clearTimeout(_rpHistorySyncTimer);
        _rpHistorySyncTimer = setTimeout(() => {
            const expect = _rpPendingExpectChange;
            _rpPendingExpectChange = false;
            loadFromIndexedDB(5, expect);
        }, delay);
    }

    function _rpCheckDomState() {
        if (location.pathname !== _rpLastPath) {
            _rpLastPath = location.pathname;
            window.__rpLastHistoryPayload = null;
            window.__rpLastHistorySignature = '';
            window.__rpLastAssistantNode = null;
            _rpWasGenerating = false;
            _rpScheduleHistorySync(600, true);
            return;
        }

        const generating = _rpIsGenerating();
        const assistants = document.querySelectorAll('.ds-assistant-message-main-content');
        const lastAssistant = assistants[assistants.length - 1] || null;

        if (_rpWasGenerating && !generating) {
            _rpScheduleHistorySync(800, true);
        }

        if (lastAssistant && lastAssistant !== window.__rpLastAssistantNode && !generating) {
            window.__rpLastAssistantNode = lastAssistant;
            _rpScheduleHistorySync(900, true);
        }

        _rpWasGenerating = generating;
    }

    function _rpInstallHistoryObservers() {
        if (window.__rpHistoryObserversInstalled) return;
        window.__rpHistoryObserversInstalled = true;

        const target = document.body || document.documentElement;

        const observer = new MutationObserver(() => {
            if (_rpObsCheckTimer) return;
            _rpObsCheckTimer = setTimeout(() => {
                _rpObsCheckTimer = null;
                _rpCheckDomState();
            }, 150);
        });

        observer.observe(target, {
            childList: true,
            subtree: true,
            attributes: true,
            attributeFilter: ['class', 'aria-disabled']
        });

        for (const method of ['pushState', 'replaceState']) {
            const orig = history[method];
            if (!orig) continue;
            history[method] = function (...args) {
                const result = orig.apply(this, args);
                setTimeout(() => {
                    if (location.pathname !== _rpLastPath) {
                        _rpLastPath = location.pathname;
                        window.__rpLastHistoryPayload = null;
                        window.__rpLastHistorySignature = '';
                        window.__rpLastAssistantNode = null;
                        _rpWasGenerating = false;
                        _rpScheduleHistorySync(600, true);
                    }
                }, 100);
                return result;
            };
        }

        window.addEventListener('popstate', () => {
            if (location.pathname !== _rpLastPath) {
                _rpLastPath = location.pathname;
                window.__rpLastHistoryPayload = null;
                window.__rpLastHistorySignature = '';
                window.__rpLastAssistantNode = null;
                _rpWasGenerating = false;
                _rpScheduleHistorySync(600, true);
            }
        });
    }

    const origFetch = window.fetch;
    window.fetch = async function (...args) {
        const url = typeof args[0] === 'string' ? args[0] : (args[0]?.url || '');
        const response = await origFetch.apply(this, args);

        try {
            if (url.includes('history_messages')) {
                const clone = response.clone();
                clone.json().then(data => handleHistoryJson(data, 'fetch')).catch(() => {});
            } else if (
                url.includes('/chat/completion') ||
                url.includes('/chat/continue') ||
                url.includes('/chat/regenerate')
            ) {
                const clone = response.clone();
                clone.text().then(() => {
                    setTimeout(() => loadFromIndexedDB(2, true), 500);
                }).catch(() => {});
            }
        } catch (_) {}

        return response;
    };

    const origOpen = XMLHttpRequest.prototype.open;
    const origSend = XMLHttpRequest.prototype.send;

    XMLHttpRequest.prototype.open = function (method, url, ...rest) {
        this.__rpUrl = typeof url === 'string' ? url : (url?.toString() || '');
        return origOpen.apply(this, [method, url, ...rest]);
    };

    XMLHttpRequest.prototype.send = function (...args) {
        if (this.__rpUrl && this.__rpUrl.includes('history_messages')) {
            this.addEventListener('load', function () {
                if (this.status === 200 && typeof this.responseText === 'string') {
                    try {
                        handleHistoryJson(JSON.parse(this.responseText), 'XHR');
                    } catch (_) {}
                }
            });
        }
        return origSend.apply(this, args);
    };

    // Единая точка инициализации — без дублирования внизу файла
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            setTimeout(() => {
                _rpInstallHistoryObservers();
                loadFromIndexedDB(3, false);
            }, 300);
        });
    } else {
        setTimeout(() => {
            _rpInstallHistoryObservers();
            loadFromIndexedDB(3, false);
        }, 300);
    }

    window.__rpRefreshHistory = function () {
        loadFromIndexedDB(2, true);
    };

    console.log('[RP History] history_interceptor.js (fragments + fetch + IndexedDB + observer) installed');
})();