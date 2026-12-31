(function () {
    if (window.__rpStreamObserverInstalled) return;
    window.__rpStreamObserverInstalled = true;
    console.log("[RP Guard] stream_observer.js loaded");

    let lastContent = "";
    let lastReasoning = "";
    let lastAssistantNode = null;
    let lastPath = location.pathname;

    function post(type, content) {
        if (window.pythonBridge && window.__rpWorldStateReady) {
            window.pythonBridge.postMessage(JSON.stringify({ type, content }));
        }
    }

    function getLatestAssistantNode() {
        const nodes = document.querySelectorAll('.ds-assistant-message-main-content');
        return nodes.length ? nodes[nodes.length - 1] : null;
    }

    function collectContent() {
        const node = getLatestAssistantNode();
        if (!node) return "";

        const blocks = node.querySelectorAll('.ds-markdown-paragraph, .fbb737a4');
        const parts = [];

        blocks.forEach(el => {
            if (el.closest('.rp-meta-panel, .rp-processed-meta, ._74c0879, .ds-think-content')) {
                return;
            }
            const text = (el.innerText || el.textContent || "").trim();
            if (text) parts.push(text);
        });

        if (parts.length > 0) {
            return parts.join('\n');
        }

        // Фоллбэк, если вёрстка без ds-markdown-paragraph
        const clone = node.cloneNode(true);
        clone.querySelectorAll('.rp-meta-panel, .rp-processed-meta, ._74c0879, .ds-think-content')
            .forEach(el => el.remove());
        return (clone.textContent || "").trim();
    }

    function collectReasoning() {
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
        }, 250);
    }

    function tick() {
        if (location.pathname !== lastPath) {
            lastPath = location.pathname;
            lastContent = "";
            lastReasoning = "";
            lastAssistantNode = null;
        }

        const node = getLatestAssistantNode();
        if (node && node !== lastAssistantNode) {
            lastAssistantNode = node;
            lastContent = "";
            lastReasoning = "";
        }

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