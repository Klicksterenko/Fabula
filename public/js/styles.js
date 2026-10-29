(function() {
    const newBg = '#090909';           // основной фон страницы
    const inputBg = '#121212';         // тёмный фон для textarea (можно сделать '#151518' или '#0F0F11')
    const inputBorder = '#2A2A2E';     // бордер, чтобы не сливался полностью
    const textColor = '#E5E5E5';

    const darkStyle = document.createElement('style');
    darkStyle.id = 'deepseek-ultra-dark-textarea';
    darkStyle.textContent = `
        @import url('https://fonts.googleapis.com/css2?family=Ysabeau:ital,wght@0,300;0,400;0,500;0,600;1,400&display=swap');

        :root,
        html,
        body,
        [data-ds-dark-theme],
        .dark {
            /* Основное (оставляем как было) */
            --dsr-bg: ${newBg} !important;
            --background: ${newBg} !important;
            --dsw-alias-bg-base: ${newBg} !important;
            --ds-rgb-neutral-900: 16, 16, 16 !important;
            --ds-rgb-neutral-950: 16, 16, 16 !important;

            /* === textarea / input специфичные переменные === */
            --ds-rgb-input: 26, 26, 28 !important;           /* #1A1A1C */
            --ds-rgb-input-strong: 26, 26, 28 !important;
            --ds-rgb-input-focus: 20, 20, 22 !important;
            --ds-input-bg: ${inputBg} !important;
            --dsr-input-bg: ${inputBg} !important;
            --dsw-input-bg: ${inputBg} !important;
            --dsw-specific-input-major: ${inputBg} !important;

            /* Текст и бордеры в поле ввода */
            --ds-rgb-primary-foreground: 229, 229, 229 !important;
            --ds-input-border: ${inputBorder} !important;
            --dsr-input-border: ${inputBorder} !important;

            --custom-font-size: 18px;
            --custom-line-height: 1.6; /* Увеличили с 1.4 для комфортного чтения */
            --custom-font-family: "Ysabeau", "Bahnschrift", sans-serif;
        }

        * {
            font-family: var(--custom-font-family);
        }

        .ds-virtual-list-items {
            padding-left: 20px !important;
            padding-right: 0 !important;
        }

        .ds-markdown-paragraph {
            font-size: var(--custom-font-size);
            line-height: var(--custom-line-height);
        }

        .fbb737a4 {
            font-size: var(--custom-font-size);
            line-height: var(--custom-line-height);
            max-width: 100%;
            margin-top: 20px;
            background: rgba(9, 9, 9, 0.6) !important;
            backdrop-filter: blur(20px);
            border-radius: 24px;
            border: 1px solid rgba(255, 255, 255, 0.1);
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.6),
                inset 0 1px 0 rgba(255, 255, 255, 0.03),
                0 0 1px rgba(255, 255, 255, 0.2);
            position: relative;
            overflow: hidden;
            isolation: isolate;
        }

        /* Монохромное внешнее свечение */
        .fbb737a4::before {
            content: '';
            position: absolute;
            inset: -3px;
            border-radius: 26px;
                    background: radial-gradient(circle at 40% 50%, rgba(200, 200, 210, 0.1), transparent 80%);
                    filter: blur(12px);
                    z-index: -2;
                    pointer-events: none;
                }

                /* Звёздная пыль (только чёрно-белые точки) */
                .fbb737a4::after {
                    content: '';
                    position: absolute;
                    inset: 0;
                    border-radius: 24px;
                    background-image: radial-gradient(1px 1px at 15% 25%, rgba(255,255,240,0.25) 0%, transparent 2%),
                                      radial-gradient(1.2px 1.2px at 85% 70%, rgba(220,220,240,0.2) 0%, transparent 3%),
                                      radial-gradient(0.8px 0.8px at 50% 90%, rgba(255,255,255,0.3) 0%, transparent 2%);
                    background-size: 70px 70px, 110px 110px, 90px 90px;
                    background-repeat: repeat;
                    background-position: 0 0, 15px 20px, -8px -12px;
                    pointer-events: none;
                    opacity: 0.35;
                    mix-blend-mode: screen;
                }

                /* Жёсткое переопределение для самого textarea и его обёрток */
                textarea,
                [role="textbox"],
                .ds-textarea,
                .ds-input,
                [data-ds-dark-theme] textarea,
                .d72636e2 textarea {
                    background-color: ${inputBg} !important;
                    background: ${inputBg} !important;
                    border-color: ${inputBorder} !important;
                    color: ${textColor} !important;

                    font-family: var(--custom-font-family) !important;
                    font-size: 17px !important;
                    line-height: 1.5 !important;
                    letter-spacing: 0.3px !important;
                }

                /* Фокусное состояние */
                textarea:focus,
                .ds-textarea:focus,
                [role="textbox"]:focus {
                    background-color: ${inputBg} !important;
                    border-color: ${inputBorder} !important;
                }

                [data-ds-dark-theme] ._6ffc3c9 {
                    background-color: transparent !important;
                }

                /* Базовое состояние обычной кнопки (не выбранной) */
                .ds-toggle-button {
                    background: rgba(20, 20, 25, 0.7) !important;
                    border: 1px solid rgba(255, 255, 255, 0.08) !important;
                    border-radius: 24px !important;
                    color: #ccc !important;
                    font-weight: 500;
                    padding: 6px 16px;
                    backdrop-filter: blur(4px);
                    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
                    box-shadow: inset 0 1px 0 rgba(255,255,255,0.05), 0 2px 4px rgba(0,0,0,0.3);
                }

                .ds-toggle-button:hover:not(.ds-toggle-button--disabled) {
                    background: rgba(30, 30, 38, 0.85) !important;
                    border-color: rgba(255, 255, 255, 0.2) !important;
                    box-shadow: inset 0 1px 1px rgba(255,255,255,0.1), 0 4px 8px rgba(0,0,0,0.4);
                    color: #eee;
                }

                /* ========= ВЫБРАННАЯ КНОПКА — КОСМИЧЕСКИЙ ВАЙБ ========= */
                .ds-toggle-button--selected {
                    background: linear-gradient(135deg, rgba(25, 25, 35, 0.9), rgba(10, 10, 15, 0.95)) !important;
                    border: 1px solid rgba(200, 200, 220, 0.4) !important;
                    border-radius: 24px !important;
                    color: white !important;
                    backdrop-filter: blur(8px);
                    box-shadow:
                        inset 0 1px 0 rgba(255,255,255,0.1),
                        0 4px 12px rgba(0,0,0,0.4),
                        0 0 12px rgba(180, 180, 220, 0.2) !important;
                    position: relative;
                    overflow: hidden;
                    transition: all 0.35s ease;
                }

                /* Космическая пыль (анимированные блики) */
                .ds-toggle-button--selected::before {
                    content: '';
                    position: absolute;
                    inset: 0;
                    background:
                        radial-gradient(circle at 20% 30%, rgba(255,255,255,0.08) 0%, transparent 60%),
                        radial-gradient(circle at 80% 70%, rgba(200,200,255,0.06) 0%, transparent 50%);
                    pointer-events: none;
                    opacity: 0.7;
                    animation: cosmicDrift 12s infinite linear;
                }

                /* Свечение при наведении */
                .ds-toggle-button--selected:hover:not(.ds-toggle-button--disabled) {
                    background: linear-gradient(135deg, rgba(35, 35, 48, 0.95), rgba(15, 15, 22, 0.98)) !important;
                    border-color: rgba(220, 220, 255, 0.6) !important;
                    box-shadow:
                        inset 0 1px 0 rgba(255,255,255,0.15),
                        0 6px 16px rgba(0,0,0,0.5),
                        0 0 20px rgba(180, 180, 240, 0.35) !important;
                    transform: translateY(-1px);
                }

                /* Анимация пыли */
                @keyframes cosmicDrift {
                    0% { transform: translate(0, 0) scale(1); opacity: 0.5; }
                    50% { transform: translate(3px, -2px) scale(1.02); opacity: 0.8; }
                    100% { transform: translate(0, 0) scale(1); opacity: 0.5; }
                }

                /* Базовый стиль для всех иконок-кнопок */
                .ds-icon-button {
                    background: rgba(20, 20, 28, 0.6) !important;
                    border: 1px solid rgba(255, 255, 255, 0.1) !important;
                    border-radius: 50% !important;        /* круглая иконка */
                    backdrop-filter: blur(4px) !important;
                    box-shadow: inset 0 1px 0 rgba(255,255,255,0.05), 0 2px 5px rgba(0,0,0,0.3) !important;
                    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
                    cursor: pointer !important;
                    color: #ddd !important;
                }

                /* Размер L (large) – можно задать явно, если нужно */
                .ds-icon-button--l {
                    width: 20px !important;
                    height: 20px !important;
                    padding: 8px !important;
                }

                /* Контейнер для размеров – обеспечиваем центрирование иконки */
                .ds-icon-button--sizing-container {
                    display: inline-flex !important;
                    align-items: center !important;
                    justify-content: center !important;
                }

                /* Hover – усиление свечения и лёгкий подъём */
                .ds-icon-button:hover:not(.ds-icon-button--disabled) {
                    background: rgba(35, 35, 45, 0.85) !important;
                    border-color: rgba(220, 220, 255, 0.4) !important;
                    box-shadow: inset 0 1px 1px rgba(255,255,255,0.1), 0 4px 12px rgba(0,0,0,0.4), 0 0 12px rgba(180,180,240,0.25) !important;
                    transform: translateY(-1px) !important;
                    color: white !important;
                }

                /* Активное состояние (нажатие) */
                .ds-icon-button:active:not(.ds-icon-button--disabled) {
                    transform: translateY(1px) !important;
                    box-shadow: inset 0 1px 2px rgba(0,0,0,0.3), 0 2px 5px rgba(0,0,0,0.2) !important;
                    background: rgba(15, 15, 22, 0.9) !important;
                }

                /* Фокус (для доступности) */
                .ds-icon-button:focus-visible:not(.ds-icon-button--disabled) {
                    outline: none !important;
                    box-shadow: 0 0 0 3px rgba(180, 180, 240, 0.5), 0 0 15px rgba(180,180,240,0.3) !important;
                    border-color: rgba(220, 220, 255, 0.6) !important;
                }

                /* Disabled состояние */
                .ds-icon-button--disabled,
                .ds-icon-button:disabled {
                    opacity: 0.45 !important;
                    cursor: not-allowed !important;
                    filter: grayscale(0.15) !important;
                    transform: none !important;
                    box-shadow: none !important;
                    backdrop-filter: blur(2px) !important;
                }

                /* ===== КОСМИЧЕСКАЯ ПЫЛЬ (анимированный блик) ===== */
                .ds-icon-button::before {
                    content: '';
                    position: absolute;
                    top: 0;
                    left: 0;
                    right: 0;
                    bottom: 0;
                    border-radius: inherit;
                    background: radial-gradient(circle at 30% 40%, rgba(255,255,255,0.1) 0%, transparent 70%);
                    pointer-events: none;
                    opacity: 0;
                    transition: opacity 0.3s ease;
                }

                /* Показываем пыль при наведении на активную кнопку */
                .ds-icon-button:hover:not(.ds-icon-button--disabled)::before {
                    opacity: 0.7;
                    animation: cosmicDrift 8s infinite linear;
                }

                .ds-icon-button--l {
                    width: 20px !important;
                    height: 20px !important;
                    min-width: 20px !important;
                    max-width: 20px !important;
                    flex-shrink: 0 !important;
                    display: inline-flex !important;
                    align-items: center !important;
                    justify-content: center !important;
                }

                .e5bf614e {
                    background: #151518;
                }

                .e5bf614e .ds-icon-button {
                    backdrop-filter: none !important;
                    box-shadow: none !important;
                }

                .e5bf614e .ds-icon-button--l {
                    border: none !important;
                    background: transparent !important;
                }

                .e5bf614e .ds-icon-button:hover:not(.ds-icon-button--disabled) {
                    background: none !important;
                    border-color: none !important;
                    box-shadow: none !important;
                    color: white !important;
                }

                /* Скрываем Like, Dislike, Share по началу пути SVG (современные браузеры) */
                .ds-flex._54866f7 div[role="button"]:has(svg path[d^="M8.27868"]) { /* Like */
                    display: none !important;
                }
                .ds-flex._54866f7 div[role="button"]:has(svg path[d^="M7.72451"]) { /* Dislike */
                    display: none !important;
                }
                .ds-flex._54866f7 div[role="button"]:has(svg path[d^="M7.95889"]) { /* Share */
                    display: none !important;
                }

                /* Скрываем кнопку Share в шапке сайта */
                div[role="button"].ds-button--iconLabelPrimary:has(svg path[d^="M7.95889"]),
                div[role="button"].ds-button--iconLabelPrimary:has(svg path[d^="M9.73047"]) {
                    display: none !important;
                }
            `;
    document.head.appendChild(darkStyle);

    // Fallback для динамически создаваемых элементов
    function fixTextarea(el) {
        if (!el || el.nodeType !== 1) return;
        const tag = el.tagName.toLowerCase();
        if (tag === 'textarea' || el.getAttribute('role') === 'textbox' ||
            el.classList.contains('ds-textarea') || el.classList.contains('ds-input')) {

            el.style.setProperty('background-color', inputBg, 'important');
            el.style.setProperty('background', inputBg, 'important');
            el.style.setProperty('color', textColor, 'important');
            el.style.setProperty('border-color', inputBorder, 'important');
            el.style.setProperty('font-family', '"Ysabeau", "Bahnschrift", sans-serif', 'important');
        }
    }

    // Функция для скрытия ненужных кнопок
    function hideUnwantedButtons(rootNode = document) {
        if (!rootNode.querySelectorAll) return;

        // 1. Скрываем кнопки в действиях сообщений (Like, Dislike, Share)
        const actionContainers = rootNode.querySelectorAll('.ds-flex._54866f7');
        actionContainers.forEach(container => {
            const buttons = container.querySelectorAll('div[role="button"]');
            buttons.forEach(btn => {
                const svgPath = btn.querySelector('svg path');
                if (svgPath) {
                    const d = svgPath.getAttribute('d') || '';
                    if (d.startsWith('M8.27868') || // Like
                        d.startsWith('M7.72451') || // Dislike
                        d.startsWith('M7.95889')) { // Share
                        btn.style.display = 'none';
                    }
                }
            });
        });

        // 2. Скрываем кнопку Share в шапке сайта
        document.querySelectorAll('.ds-button--iconLabelPrimary').forEach(btn => {
            const svgPath = btn.querySelector('svg path');
            if (svgPath) {
                const d = svgPath.getAttribute('d') || '';
                // Поддерживаем оба варианта SVG: старый (16x16) и новый (20x20)
                if (d.startsWith('M7.95889') || d.startsWith('M9.73047')) {
                    btn.style.display = 'none';
                }
            }
        });
    }

    document.querySelectorAll('textarea, [role="textbox"], .ds-textarea, .ds-input').forEach(fixTextarea);

    // Первичный вызов при загрузке
    hideUnwantedButtons();

    const observer = new MutationObserver(mutations => {
        mutations.forEach(mutation => {
            mutation.addedNodes.forEach(node => {
                if (node.nodeType === 1) {
                    fixTextarea(node);
                    hideUnwantedButtons(node);

                    node.querySelectorAll('textarea, [role="textbox"], .ds-textarea, .ds-input')
                        .forEach(fixTextarea);
                }
            });
        });
    });

    observer.observe(document.body, { childList: true, subtree: true });

    console.log('%c[DeepSeek Dark] Textarea fixed to deeper color', 'color:#0f0');
})();