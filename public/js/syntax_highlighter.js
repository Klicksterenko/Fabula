(function() {
    'use strict';

    // ----- НАСТРОЙКИ -----
    const FORMATS = {
        character: { color: '#a78bfa', fontWeight: 'bold' },
        action:    { color: '#c084fc' },
        ooc:       { color: '#94a3b8' },
        emotion:   { color: '#b4a4e0' },
        warning:   { color: '#facc15' }
    };

    // ----- СТИЛИ -----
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

    // ----- ПАТТЕРНЫ ПОДСВЕТКИ -----
    const PATTERNS = [
        { regex: /\[\s*Warning\s*:[^\]]*\]/gi, format: 'warning' },
        { regex: /\[\s*OOC\b[^\]]*\]/gi, format: 'ooc' },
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
                    if (node.parentElement?.closest?.('.rp-character, .rp-action, .rp-emotion, .rp-warning, .rp-quote')) {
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
        }, 1500));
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