(function() {
    'use strict';

    // ---------- КОНФИГУРАЦИЯ ----------
    const META_PATTERN = /^\s*\[([^\]]+)\]\s*/;

    // ========= НОВЫЕ СТИЛИ — ПОЛНОСТЬЮ В СТИЛИСТИКЕ STYLES.JS =========
    const PANEL_STYLES = `
        .rp-meta-panel {
            display: flex !important;
            align-items: center !important;
            gap: 16px !important;
            margin: 22px 0 !important;
            padding: 8px 20px !important;

            /* Стеклянный фон, как у .fbb737a4 */
            background: rgba(9, 9, 9, 0.6) !important;
            backdrop-filter: blur(20px) !important;
            border-radius: 24px !important;
            border: 1px solid rgba(255, 255, 255, 0.1) !important;

            /* Тени — внешняя и внутренняя подсветка */
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.6),
                        inset 0 1px 0 rgba(255, 255, 255, 0.03),
                        0 0 1px rgba(255, 255, 255, 0.2) !important;

            font-family: 'SF Mono', 'Monaco', 'Cascadia Code', 'Roboto Mono', monospace !important;
            color: #e5e5e5 !important;
            text-shadow: 0 1px 2px rgba(0,0,0,0.4) !important;
            position: relative !important;
            isolation: isolate !important;
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
            font-size: 0.9em !important;
            letter-spacing: 0.2px;
        }

        /* Звёздная пыль (как у .fbb737a4::after) */
        .rp-meta-panel::after {
            content: '' !important;
            position: absolute !important;
            inset: 0 !important;
            border-radius: 24px !important;
            background-image: radial-gradient(1px 1px at 15% 25%, rgba(255,255,240,0.25) 0%, transparent 2%),
                              radial-gradient(1.2px 1.2px at 85% 70%, rgba(220,220,240,0.2) 0%, transparent 3%),
                              radial-gradient(0.8px 0.8px at 50% 90%, rgba(255,255,255,0.3) 0%, transparent 2%) !important;
            background-size: 70px 70px, 110px 110px, 90px 90px !important;
            background-repeat: repeat !important;
            background-position: 0 0, 15px 20px, -8px -12px !important;
            pointer-events: none !important;
            opacity: 0.35 !important;
            mix-blend-mode: screen !important;
            z-index: -1 !important;
        }

        /* Монохромное внешнее свечение (как у .fbb737a4::before) */
        .rp-meta-panel::before {
            content: '' !important;
            position: absolute !important;
            inset: -3px !important;
            border-radius: 26px !important;
            background: radial-gradient(circle at 40% 50%, rgba(200, 200, 210, 0.1), transparent 80%) !important;
            filter: blur(12px) !important;
            z-index: -2 !important;
            pointer-events: none !important;
        }

        /* Блок локации */
        .rp-meta-location {
            display: flex !important;
            align-items: center !important;
            gap: 10px !important;
            flex-wrap: wrap !important;
        }

        .rp-meta-icon {
            font-size: 1.2em !important;
            line-height: 1 !important;
            filter: drop-shadow(0 0 5px rgba(180, 180, 220, 0.6)) !important;
            opacity: 0.9 !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            transition: filter 0.2s ease;
        }

        .rp-meta-panel:hover .rp-meta-icon {
            filter: drop-shadow(0 0 8px rgba(200, 200, 240, 0.8)) !important;
        }

        .rp-meta-location-text {
            display: flex !important;
            flex-wrap: wrap !important;
            align-items: center !important;
            column-gap: 6px !important;
            row-gap: 4px !important;
        }

        .rp-meta-location-part {
            background: rgba(255, 255, 255, 0.04) !important;
            padding: 4px 12px !important;
            border-radius: 40px !important;
            border: 0.5px solid rgba(255, 255, 255, 0.12) !important;
            backdrop-filter: blur(4px) !important;
            font-weight: 500 !important;
            color: #e0e0e0 !important;
            transition: all 0.2s;
        }

        .rp-meta-panel:hover .rp-meta-location-part {
            background: rgba(255, 255, 255, 0.08) !important;
            border-color: rgba(255, 255, 255, 0.25) !important;
        }

        .rp-meta-separator {
            margin: 0 2px !important;
            opacity: 0.5 !important;
            color: #bbb !important;
            font-size: 1.1em;
        }

        /* Блок даты/времени */
        .rp-meta-datetime {
            display: flex !important;
            align-items: center !important;
            gap: 8px !important;
            margin-left: auto !important;
            padding-left: 18px !important;
            border-left: 1px solid rgba(255, 255, 255, 0.15) !important;
        }

        .rp-meta-datetime-text {
            font-weight: 400 !important;
            letter-spacing: 0.3px !important;
            color: #ddd !important;
            background: rgba(0,0,0,0.2) !important;
            padding: 4px 10px !important;
            border-radius: 32px !important;
            backdrop-filter: blur(2px);
        }

        /* Адаптив */
        @media (max-width: 600px) {
            .rp-meta-panel {
                flex-direction: column !important;
                align-items: flex-start !important;
                gap: 10px !important;
            }
            .rp-meta-datetime {
                margin-left: 0 !important;
                padding-left: 0 !important;
                border-left: none !important;
                width: 100%;
                justify-content: flex-start;
            }
        }
    `;

    // ---------- ВСТАВЛЯЕМ СТИЛИ ----------
    if (!document.getElementById('rp-meta-panel-styles')) {
        const styleEl = document.createElement('style');
        styleEl.id = 'rp-meta-panel-styles';
        styleEl.textContent = PANEL_STYLES;
        document.head.appendChild(styleEl);
    }

    // ---------- ПАРСЕР МЕТА-СТРОКИ (без изменений, логика та же) ----------
    function parseMetaContent(metaStr) {
        const cleaned = metaStr.replace(/\s+/g, ' ').trim();
        if (!cleaned) return null;
        const dashIndex = cleaned.indexOf('—');
        if (dashIndex === -1) {
            return { locationRaw: cleaned, datetime: null };
        }
        const locationRaw = cleaned.substring(0, dashIndex).trim();
        let datetime = cleaned.substring(dashIndex + 1).trim();
        datetime = datetime.replace(/:\s*$/, '').trim();
        return { locationRaw, datetime: datetime || null };
    }

    function splitLocation(locationStr) {
        return locationStr.split(',').map(s => s.trim()).filter(s => s.length > 0);
    }

    // ---------- СОЗДАНИЕ ПАНЕЛИ (обновлённая структура, но без лишних обёрток) ----------
    function createMetaPanel(parsed) {
        const panel = document.createElement('div');
        panel.className = 'rp-meta-panel';

        // Локация
        const locationDiv = document.createElement('div');
        locationDiv.className = 'rp-meta-location';

        const locIcon = document.createElement('span');
        locIcon.className = 'rp-meta-icon';
        locIcon.textContent = '📍';
        locationDiv.appendChild(locIcon);

        const locTextDiv = document.createElement('div');
        locTextDiv.className = 'rp-meta-location-text';

        if (parsed.locationRaw) {
            const parts = splitLocation(parsed.locationRaw);
            parts.forEach((part, idx) => {
                const span = document.createElement('span');
                span.className = 'rp-meta-location-part';
                span.textContent = part.charAt(0).toUpperCase() + part.slice(1);
                locTextDiv.appendChild(span);
                if (idx < parts.length - 1) {
                    const sep = document.createElement('span');
                    sep.className = 'rp-meta-separator';
                    sep.textContent = '›';
                    locTextDiv.appendChild(sep);
                }
            });
        } else {
            const span = document.createElement('span');
            span.className = 'rp-meta-location-part';
            span.textContent = 'Неизвестная локация';
            locTextDiv.appendChild(span);
        }
        locationDiv.appendChild(locTextDiv);
        panel.appendChild(locationDiv);

        // Дата/время
        if (parsed.datetime) {
            const datetimeDiv = document.createElement('div');
            datetimeDiv.className = 'rp-meta-datetime';
            const timeIcon = document.createElement('span');
            timeIcon.className = 'rp-meta-icon';
            timeIcon.textContent = '🕒';
            datetimeDiv.appendChild(timeIcon);
            const datetimeText = document.createElement('span');
            datetimeText.className = 'rp-meta-datetime-text';
            datetimeText.textContent = parsed.datetime;
            datetimeDiv.appendChild(datetimeText);
            panel.appendChild(datetimeDiv);
        }

        return panel;
    }

    // ---------- ОСНОВНАЯ ФУНКЦИЯ ОБРАБОТКИ СООБЩЕНИЯ ----------
    function processMessage(container) {
        if (container.closest('._74c0879, .ds-think-content')) return;

        let thinkingBlock = null;
        if (container.matches('.ds-markdown-paragraph, .fbb737a4')) {
            thinkingBlock = container.previousElementSibling;
            if (thinkingBlock && !thinkingBlock.classList.contains('_74c0879')) {
                thinkingBlock = null;
            }
        }

        const walker = document.createTreeWalker(
            container,
            NodeFilter.SHOW_TEXT,
            {
                acceptNode: (node) => {
                    if (node.parentElement?.closest?.('.rp-meta-panel, .rp-processed-meta')) {
                        return NodeFilter.FILTER_REJECT;
                    }
                    return NodeFilter.FILTER_ACCEPT;
                }
            }
        );

        let firstTextNode = null;
        let node;
        while ((node = walker.nextNode())) {
            if (node.nodeValue && node.nodeValue.trim().length > 0) {
                firstTextNode = node;
                break;
            }
        }
        if (!firstTextNode) return;

        const text = firstTextNode.nodeValue;
        const match = text.match(META_PATTERN);
        if (!match) return;

        const metaContent = match[1];
        // Игнорируем строки, начинающиеся с OOC: (регистронезависимо, с учётом пробелов)
        if (metaContent.trim().toLowerCase().startsWith('ooc:')) {
            return; // не обрабатываем такие строки
        }

        const parsed = parseMetaContent(metaContent);
        if (!parsed) return;

        const newText = text.replace(META_PATTERN, '');
        firstTextNode.nodeValue = newText;

        const panel = createMetaPanel(parsed);

        if (parsed) {
            const metaContent = parsed.locationRaw + (parsed.datetime ? ` — ${parsed.datetime}` : '');
            if (typeof window.rpProcessWorldState === 'function') {
                window.rpProcessWorldState(metaContent);
            }
        }

        let insertBeforeElement = container;
        if (thinkingBlock) {
            insertBeforeElement = thinkingBlock.nextSibling;
            thinkingBlock.parentNode.insertBefore(panel, insertBeforeElement);
        } else {
            container.parentNode.insertBefore(panel, container);
        }

        container.classList.add('rp-processed-meta');
    }

    function processAllMessages() {
        const containers = document.querySelectorAll('.ds-markdown-paragraph, .fbb737a4');
        containers.forEach(container => {
            if (container.closest('._74c0879, .ds-think-content')) return;
            if (!container.classList.contains('rp-processed-meta')) {
                processMessage(container);
            }
        });
    }

    const observer = new MutationObserver((mutations) => {
        for (const mut of mutations) {
            if (mut.type !== 'childList') continue;
            for (const node of mut.addedNodes) {
                if (node.nodeType !== 1) continue;

                if (node.matches && node.matches('.ds-markdown-paragraph, .fbb737a4')) {
                    if (!node.closest('._74c0879, .ds-think-content')) {
                        setTimeout(() => processMessage(node), 1000);
                    }
                }

                const inner = node.querySelectorAll
                    ? node.querySelectorAll('.ds-markdown-paragraph, .fbb737a4')
                    : null;

                if (inner && inner.length) {
                    inner.forEach(c => {
                        if (!c.closest('._74c0879, .ds-think-content')) {
                            setTimeout(() => processMessage(c), 500);
                        }
                    });
                }
            }
        }
    });

    function start() {
        processAllMessages();
        observer.observe(document.body, { childList: true, subtree: true });
    }

    window.rpProcessMessage = processMessage;
    window.rpProcessAllMessages = processAllMessages;

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start);
    } else {
        start();
    }
})();