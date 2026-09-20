// send_text.js
function sendMessageToDeepSeek(text) {
    function findInput() {
        return document.querySelector('textarea[placeholder*="Message DeepSeek"]') ||
               document.querySelector('textarea');
    }

    const input = findInput();
    if (!input) {
        console.error('Input not found');
        return false;
    }

    input.focus();

    // Устанавливаем значение через родной setter (React отслеживает)
    const nativeSetter = Object.getOwnPropertyDescriptor(
        window.HTMLTextAreaElement.prototype, 'value'
    ).set;
    nativeSetter.call(input, text);

    // Событие input для React
    const event = new Event('input', { bubbles: true, cancelable: true });
    Object.defineProperty(event, 'target', { value: input, enumerable: true });
    input.dispatchEvent(event);

    // Дополнительное событие change
    input.dispatchEvent(new Event('change', { bubbles: true }));

    // Имитация нажатия Enter
    setTimeout(() => {
        const enterEvent = new KeyboardEvent('keydown', {
            key: 'Enter',
            code: 'Enter',
            keyCode: 13,
            which: 13,
            bubbles: true,
            cancelable: true
        });
        input.dispatchEvent(enterEvent);

        // Запасной вариант — кнопка отправки
        const sendBtn = document.querySelector('button[type="submit"]') ||
                        Array.from(document.querySelectorAll('button')).find(btn =>
                            btn.innerText.toLowerCase().includes('send') ||
                            btn.innerText.toLowerCase().includes('отправить')
                        );
        if (sendBtn) sendBtn.click();
    }, 100);

    return true;
}