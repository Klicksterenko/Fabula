(function() {
    if (window.__rpStreamObserverInstalled) return;
    window.__rpStreamObserverInstalled = true;
    console.log("[RP Guard] stream_observer.js успешно загружен!");

    let lastText = "";

    function sendToPython(text) {
        if (window.pythonBridge && window.__rpWorldStateReady) {
            window.pythonBridge.postMessage(JSON.stringify({
                type: 'textStreamUpdate',
                content: text
            }));
        }
    }

    const observer = new MutationObserver(() => {
        // Используем селектор из твоего text_sender.py
        const blocks = document.querySelectorAll('.ds-markdown-paragraph, .fbb737a4');
        if (blocks.length === 0) return;

        const lastMessage = blocks[blocks.length - 1];
        const currentText = lastMessage.innerText;

        if (currentText && currentText !== lastText) {
            lastText = currentText;
            console.log(`[RP Guard] Отправка текста в Python (${currentText.length} символов)`);
            sendToPython(currentText);
        }
    });

    observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true
    });

    console.log("[RP Guard] MutationObserver запущен и слушает DOM.");
})();