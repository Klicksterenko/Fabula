(function () {
    'use strict';
    if (window.__rpHistoryInterceptorInstalled) return;
    window.__rpHistoryInterceptorInstalled = true;

    window.__rpLastHistoryPayload = null;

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

    // Извлекает текст и мысли из современной структуры fragments или legacy-полей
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
                    // REQUEST, RESPONSE и прочие текстовые блоки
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
            if (m && m.message_id != null) {
                byId.set(m.message_id, m);
            }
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

        if (branch.length === 0) {
            branch = messages;
        }

        const normalized = branch.map(m => {
            const { content, thinking } = parseMessageFields(m);
            const rawRole = (m.role || '').toUpperCase();
            return {
                id: m.message_id,
                parent_id: m.parent_id ?? null,
                role: (rawRole === 'USER' || rawRole === 'REQUEST') ? 'user' : 'assistant',
                content: content,
                thinking: thinking,
                inserted_at: m.inserted_at || null
            };
        });

        return {
            session_id: sessionId,
            messages: normalized
        };
    }

    function getSessionIdFromUrl() {
        const m = location.pathname.match(/\/chat\/s\/([a-f0-9-]{36})/i);
        return m ? m[1] : '';
    }

    function handleHistoryJson(data, sourceLabel) {
        const parsed = extractActiveBranch(data);
        if (parsed && parsed.messages.length > 0) {
            if (!parsed.session_id) parsed.session_id = getSessionIdFromUrl();
            console.log(`[RP History] Получено из ${sourceLabel}:`, parsed.messages.length, 'сообщ.');
            window.__rpLastHistoryPayload = parsed;
            flushHistoryToPython();
        }
    }

    // 1. Чтение из IndexedDB ('deepseek-chat' -> 'history-message')
    function loadFromIndexedDB(retries = 6) {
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
                        if (retries > 0) setTimeout(() => loadFromIndexedDB(retries - 1), 600);
                        return;
                    }
                    handleHistoryJson(record.data, 'IndexedDB');
                };
                getReq.onerror = function () { db.close(); };
            };
        } catch (err) {
            console.warn('[RP History] Ошибка чтения IndexedDB:', err);
        }
    }

    // 2. Перехват window.fetch (история + завершение генерации)
    const origFetch = window.fetch;
    window.fetch = async function (...args) {
        const url = typeof args[0] === 'string' ? args[0] : (args[0]?.url || '');
        const response = await origFetch.apply(this, args);

        try {
            if (url.includes('history_messages')) {
                const clone = response.clone();
                clone.json().then(data => handleHistoryJson(data, 'fetch')).catch(() => {});
            } else if (url.includes('/chat/completion') || url.includes('/chat/continue')) {
                // После завершения SSE-стрима DeepSeek сохраняет полный ответ в IndexedDB
                const clone = response.clone();
                clone.text().then(() => {
                    setTimeout(() => loadFromIndexedDB(2), 500);
                }).catch(() => {});
            }
        } catch (_) {}

        return response;
    };

    // 3. Перехват XHR как фоллбэк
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

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => setTimeout(() => loadFromIndexedDB(), 300));
    } else {
        setTimeout(() => loadFromIndexedDB(), 300);
    }

    window.__rpRefreshHistory = function () {
        loadFromIndexedDB(2);
    };

    console.log('[RP History] history_interceptor.js (fragments + fetch + IndexedDB) installed');
})();
