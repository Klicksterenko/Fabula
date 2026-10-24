(function() {
    if (window.__rpStreamObserverInstalled) return;
    window.__rpStreamObserverInstalled = true;
    console.log("[RP Guard] stream_observer.js loaded");

    let lastContent = "";
    let lastReasoning = "";

    function post(type, content) {
        if (window.pythonBridge && window.__rpWorldStateReady) {
            window.pythonBridge.postMessage(JSON.stringify({ type, content }));
        }
    }

    function inThinking(el) {
        return !!(el.closest && el.closest('._74c0879, .ds-think-content'));
    }

    function collectContent() {
        // Идём с конца: последний не-thinking блок — это текущий ответ.
        const blocks = document.querySelectorAll('.ds-markdown-paragraph, .fbb737a4');
        for (let i = blocks.length - 1; i >= 0; i--) {
            if (!inThinking(blocks[i])) {
                return (blocks[i].innerText || "").trim();
            }
        }
        return "";
    }

    function collectReasoning() {
        // textContent, а не innerText — thinking-блоки могут быть
        // свёрнуты (display: none), innerText вернёт пустоту.
        const blocks = document.querySelectorAll('._74c0879, .ds-think-content');
        if (blocks.length === 0) return "";
        const last = blocks[blocks.length - 1];
        return (last.textContent || "").trim();
    }

    let pending = null;
    function scheduleTick() {
        if (pending) return;
        pending = setTimeout(() => {
            pending = null;
            tick();
        }, 150);
    }

    function tick() {
        const content = collectContent();
        if (content && content !== lastContent) {
            lastContent = content;
            post('textStreamUpdate', content);
        }

        const reasoning = collectReasoning();
        if (reasoning && reasoning !== lastReasoning) {
            lastReasoning = reasoning;
            post('reasoningStreamUpdate', reasoning);
        }
    }

    const observer = new MutationObserver(scheduleTick);

    observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true
    });

    console.log("[RP Guard] MutationObserver started");
})();