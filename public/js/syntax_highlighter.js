(function() {
    'use strict';

    // ----- НАСТРОЙКИ -----
    const FORMATS = {
        character: { color: '#a78bfa', fontWeight: 'bold' },
        action:    { color: '#c084fc' },
        ooc:       { color: '#94a3b8' },
        meta:      { color: '#e2e2f0' },
        emotion:   { color: '#b4a4e0' },
        warning:   { color: '#facc15' }
    };

    // Словарь аватаров (без изменений)
    const CHARACTER_AVATARS = {
        'Ада': 'https://krasavica.info/uploads/posts/2023-01/1673536890_krasavica-info-p-ada-shelbi-aktrisa-oboi-13.jpg',
        'Ада Шелби': 'https://krasavica.info/uploads/posts/2023-01/1673536890_krasavica-info-p-ada-shelbi-aktrisa-oboi-13.jpg',
        'Томас': 'https://i.pinimg.com/736x/8a/2d/a1/8a2da1bca966c8f5933ffa192ed6ab7d.jpg',
        'Томми': 'https://i.pinimg.com/736x/8a/2d/a1/8a2da1bca966c8f5933ffa192ed6ab7d.jpg',
        'Томас Шелби': 'https://i.pinimg.com/736x/8a/2d/a1/8a2da1bca966c8f5933ffa192ed6ab7d.jpg',
        'Томми Шелби': 'https://i.pinimg.com/736x/8a/2d/a1/8a2da1bca966c8f5933ffa192ed6ab7d.jpg',
        'Артур': 'https://avatars.mds.yandex.net/i?id=19b76124942b0ab57ce3775510137efb_l-5304749-images-thumbs&n=13',
        'Артур Шелби': 'https://avatars.mds.yandex.net/i?id=19b76124942b0ab57ce3775510137efb_l-5304749-images-thumbs&n=13',
        'Джон': 'https://i.pinimg.com/736x/6e/09/6c/6e096cd12d66dc2eb287db268eed1ffa.jpg',
        'Джон Шелби': 'https://i.pinimg.com/736x/6e/09/6c/6e096cd12d66dc2eb287db268eed1ffa.jpg',
        'Майкл': 'https://oldboybarbershop.com/sites/default/files/2020-07/blog-muzhskie-strizhki-ostrye-kozyrki-4.jpg',
        'Майкл Шелби': 'https://oldboybarbershop.com/sites/default/files/2020-07/blog-muzhskie-strizhki-ostrye-kozyrki-4.jpg',
        'Полли': 'https://assets.protv.md/articles/files/thumbs/750x/2021/04/17/helen-mccrory-matusa-polly-din-peaky-blinders-a-murit-care-este-cauza-decesului5-1618656497otjdqh0.jpeg',
        'Полли Грей': 'https://assets.protv.md/articles/files/thumbs/750x/2021/04/17/helen-mccrory-matusa-polly-din-peaky-blinders-a-murit-care-este-cauza-decesului5-1618656497otjdqh0.jpeg',
        'Эсме': 'https://i.pinimg.com/originals/6f/8b/f2/6f8bf28f002fd6b577f75c51ea2a842a.png',
        'Эсме Ли': 'https://i.pinimg.com/originals/6f/8b/f2/6f8bf28f002fd6b577f75c51ea2a842a.png',
        'Эсме Шелби': 'https://i.pinimg.com/originals/6f/8b/f2/6f8bf28f002fd6b577f75c51ea2a842a.png',
        'Чарли': 'https://images.kinorium.com/movie/cast/669090/w150_166830.jpg?1621965019',
        'Чарли Стронг': 'https://images.kinorium.com/movie/cast/669090/w150_166830.jpg?1621965019',
        'Альфи': 'https://i.pinimg.com/736x/84/40/8e/84408e0b475d424a69551d981b801142.jpg',
        'Альфи Соломонс': 'https://i.pinimg.com/736x/84/40/8e/84408e0b475d424a69551d981b801142.jpg',
        'Лука': 'https://i.pinimg.com/originals/88/8d/8c/888d8c6342c284b7de0ddceab0d50706.jpg',
        'Лука Чангретта': 'https://i.pinimg.com/originals/88/8d/8c/888d8c6342c284b7de0ddceab0d50706.jpg',
        'Фрэнсис': 'https://static.tvmaze.com/uploads/images/medium_portrait/135/338934.jpg'
    };

    // ----- СТИЛИ (ОБНОВЛЁННЫЕ: убран отдельный стиль для .rp-quote, он теперь применяется к блоку) -----
    const styleId = 'rp-syntax-styles';
    if (!document.getElementById(styleId)) {
        const style = document.createElement('style');
        style.id = styleId;
        let css = '';

        for (const [name, props] of Object.entries(FORMATS)) {
            const className = `rp-${name}`;
            css += `.${className} { color: ${props.color} !important; `;
            if (props.fontWeight) css += `font-weight: ${props.fontWeight} !important; `;
            css += `} `;
        }

        css += `
            /* Подсветка strong */
            .ds-markdown-paragraph strong,
            .ds-markdown-paragraph b,
            .fbb737a4 strong,
            .fbb737a4 b {
                color: ${FORMATS.character.color} !important;
                font-weight: ${FORMATS.character.fontWeight || 'bold'} !important;
            }

            /* ===== СТИЛЬ ДЛЯ ЦИТАТ (ПРИМЕНЯЕТСЯ КО ВСЕМУ БЛОКУ) ===== */
            .ds-markdown-paragraph.rp-quote,
            .fbb737a4.rp-quote {
                color: #cbd5e1 !important;
                font-style: italic !important;
                border-left: 3px solid #a78bfa !important;
                padding-left: 12px !important;
                margin: 0 !important;
                display: block !important;
                line-height: inherit !important;
            }

            /* ===== КОСМИЧЕСКИЙ МЕТА‑БЛОК ===== */
            .rp-meta {
                display: inline-block !important;
                background: #080808 !important;
                backdrop-filter: blur(12px) !important;
                border: 1px solid rgba(180, 180, 220, 0.1) !important;
                border-radius: 8px;
                padding: 2px 16px 2px 8px !important;
                font-family: 'SF Mono', 'Monaco', 'Cascadia Code', 'Roboto Mono', monospace !important;
                font-size: 0.9em !important;
                line-height: 1.6 !important;
                color: #eaeaf5 !important;
                box-shadow:
                    inset 0 1px 2px rgba(255, 255, 255, 0.08),
                    0 4px 12px rgba(0, 0, 0, 0.4),
                    0 0 12px rgba(160, 160, 220, 0.15) !important;
                letter-spacing: 0.3px !important;
                text-shadow: 0 1px 3px rgba(0, 0, 0, 0.6) !important;
                white-space: normal !important;
                word-break: break-word !important;
                transition: all 0.25s ease !important;
                position: relative !important;
                isolation: isolate !important;
            }

            /* Анимированная звёздная пыль */
            .rp-meta::before {
                content: '' !important;
                position: absolute !important;
                inset: 0 !important;
                border-radius: inherit !important;
                pointer-events: none !important;
                opacity: 0.7 !important;
                animation: cosmicDrift 12s infinite linear !important;
                z-index: -1 !important;
            }

            @keyframes cosmicDrift {
                0% { transform: translate(0, 0) scale(1); opacity: 0.5; }
                50% { transform: translate(3px, -2px) scale(1.02); opacity: 0.8; }
                100% { transform: translate(0, 0) scale(1); opacity: 0.5; }
            }

            /* === АВАТАР: ТОЛЬКО ДЛЯ .ds-markdown-paragraph === */
            .ds-markdown-paragraph.rp-has-avatar {
                position: relative !important;
                padding-left: 3.5em !important;
                display: block !important;
                line-height: 1.45 !important;
                margin: 20px 0;
            }

            .rp-avatar {
                position: absolute !important;
                left: 0 !important;
                top: 50% !important;
                transform: translateY(-50%) !important;
                width: 2.7em !important;
                height: 2.7em !important;
                object-fit: cover !important;
                image-rendering: -webkit-optimize-contrast !important;
                image-rendering: crisp-edges !important;
                border: 2px solid grey !important;
                pointer-events: none !important;
                z-index: 1 !important;
            }

            .rp-quote {
                display: block;
                border-left: 3px solid #a78bfa;
                padding-left: 12px;
                font-style: italic;
                color: #cbd5e1;
            }
        `;
        style.textContent = css;
        document.head.appendChild(style);
    }

    // ----- ПАТТЕРНЫ ПОДСВЕТКИ (без quote) -----
    const PATTERNS = [
        { regex: /\[\s*Warning\s*:[^\]]*\]/gi, format: 'warning' },
        { regex: /\[\s*OOC\b[^\]]*\]/gi, format: 'ooc' },
        { regex: /\[[^\]\n]{1,256}\]/g, format: 'meta' },
        { regex: /(^|\n)\s*[A-Za-zА-ЯЁа-яё][A-Za-zА-ЯЁа-яё0-9 _-]{0,48}\s*:(?=\s)/gm, format: 'character' },
        { regex: /(^|\n)\s*[A-Za-zА-ЯЁа-яё][^:\n]{0,48}\([^)]{1,48}\)\s*:(?=\s)/gm, format: 'character' },
        { regex: /\([^)\n]{1,128}\)\s*:/g, format: 'emotion' },
        { regex: /\*[^*\n]+?\*/g, format: 'action' },
        { regex: /❝[^❝\n]*/g, format: 'quote' }
    ];

    // ----- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ПОДСВЕТКИ -----
    function applyHighlightToTextNode(textNode) {
        if (!textNode.nodeValue || textNode.parentElement?.closest?.('.rp-processed')) return textNode;
        let fragments = [{ text: textNode.nodeValue, highlighted: false }];

        for (const { regex, format } of PATTERNS) {
            let newFragments = [];
            for (const frag of fragments) {
                if (frag.highlighted) {
                    newFragments.push(frag);
                    continue;
                }
                let lastIndex = 0;
                let match;
                const str = frag.text;
                regex.lastIndex = 0;
                while ((match = regex.exec(str)) !== null) {
                    if (match.index > lastIndex) {
                        newFragments.push({ text: str.substring(lastIndex, match.index), highlighted: false });
                    }
                    const span = document.createElement('span');
                    span.className = `rp-${format}`;
                    span.textContent = match[0];
                    newFragments.push({ node: span, highlighted: true });
                    lastIndex = match.index + match[0].length;
                }
                if (lastIndex < str.length) {
                    newFragments.push({ text: str.substring(lastIndex), highlighted: false });
                } else if (lastIndex === 0) {
                    newFragments.push(frag);
                }
            }
            fragments = newFragments;
        }

        const hasHighlight = fragments.some(f => f.highlighted);
        if (!hasHighlight) return textNode;

        const parent = textNode.parentNode;
        if (!parent) return textNode;

        const nextSibling = textNode.nextSibling;
        parent.removeChild(textNode);

        for (const frag of fragments) {
            if (frag.node) {
                parent.insertBefore(frag.node, nextSibling);
            } else {
                parent.insertBefore(document.createTextNode(frag.text), nextSibling);
            }
        }

        const block = parent.closest?.('.ds-markdown-paragraph, .fbb737a4');
        if (block) block.classList.add('rp-processed');
        return null;
    }

    // ----- ДОБАВЛЕНИЕ АВАТАРОВ -----
    function addAvatarsToContainer(container) {
        if (!container.matches('.ds-markdown-paragraph')) return;

        const firstStrong = container.querySelector(':scope > strong');
        if (!firstStrong) return;

        const existingAvatar = container.querySelector(':scope > .rp-avatar');
        if (existingAvatar) return;

        const strongText = firstStrong.textContent.trim();
        if (strongText.length === 0) return;

        let characterName = strongText;
        let shouldAddAvatar = false;

        if (strongText.endsWith(':')) {
            characterName = strongText.slice(0, -1).trim();
            shouldAddAvatar = true;
        } else {
            const containerText = container.textContent;
            const strongIndex = containerText.indexOf(strongText);
            if (strongIndex !== -1) {
                const textAfterStrong = containerText.substring(strongIndex + strongText.length);
                if (/^\s*(\([^)]*\))?\s*:/.test(textAfterStrong)) {
                    shouldAddAvatar = true;
                }
            }
        }

        if (shouldAddAvatar && CHARACTER_AVATARS.hasOwnProperty(characterName)) {
            const avatarUrl = CHARACTER_AVATARS[characterName];
            const img = document.createElement('img');
            img.src = avatarUrl;
            img.alt = characterName;
            img.className = 'rp-avatar';

            container.classList.add('rp-has-avatar');
            container.insertBefore(img, container.firstChild);
        }
    }

    // ----- ОСНОВНАЯ ОБРАБОТКА КОНТЕЙНЕРА -----
    function highlightContainer(container) {
        if (!container.matches('.ds-markdown-paragraph, .fbb737a4')) return;

        if (container.classList.contains('rp-processed')) {
            container.classList.remove('rp-processed');
        }

        const walker = document.createTreeWalker(
            container,
            NodeFilter.SHOW_TEXT,
            {
                acceptNode: (node) => {
                    if (node.parentElement?.closest?.('.rp-character, .rp-action, .rp-meta, .rp-emotion, .rp-warning, .rp-quote')) {
                        return NodeFilter.FILTER_REJECT;
                    }
                    return NodeFilter.FILTER_ACCEPT;
                }
            }
        );
        const textNodes = [];
        let node;
        while (node = walker.nextNode()) textNodes.push(node);
        for (const tn of textNodes) {
            applyHighlightToTextNode(tn);
        }

        addAvatarsToContainer(container);

        container.classList.add('rp-processed');
    }

    function highlightAllContainers() {
        const containers = document.querySelectorAll('.ds-markdown-paragraph, .fbb737a4');
        containers.forEach(highlightContainer);
    }

    // ----- DEBOUNCE -----
    const timers = new Map();
    function scheduleHighlight(container) {
        if (timers.has(container)) {
            clearTimeout(timers.get(container));
        }
        timers.set(container, setTimeout(() => {
            highlightContainer(container);
            timers.delete(container);
        }, 200));
    }

    // ----- НАБЛЮДЕНИЕ -----
    const observer = new MutationObserver((mutations) => {
        const affectedContainers = new Set();
        for (const mut of mutations) {
            if (mut.type === 'childList') {
                for (const node of mut.addedNodes) {
                    if (node.nodeType === 1) {
                        if (node.matches?.('.ds-markdown-paragraph, .fbb737a4')) {
                            affectedContainers.add(node);
                        }
                        const inner = node.querySelectorAll?.('.ds-markdown-paragraph, .fbb737a4');
                        if (inner) inner.forEach(c => affectedContainers.add(c));
                    }
                }
            }
            const targetContainer = mut.target.closest?.('.ds-markdown-paragraph, .fbb737a4');
            if (targetContainer) affectedContainers.add(targetContainer);
        }
        for (const container of affectedContainers) {
            scheduleHighlight(container);
        }
    });

    observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true,
        characterDataOldValue: false
    });

    // ----- ЗАПУСК -----
    function start() {
        highlightAllContainers();
        observer.observe(document.body, { childList: true, subtree: true });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start);
    } else {
        start();
    }
})();