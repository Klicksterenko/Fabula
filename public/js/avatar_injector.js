/**
 * Скрипт для внедрения аватаров персонажей в ответы DeepSeek.
 *
 * Работает в паре с syntax_highlighter.js. Поскольку хайлайтер
 * оборачивает имена в <span class="rp-character"> (заменяя стандартный
 * <strong>), этот скрипт ищет именно такой класс.
 *
 * Данные приходят из Python (webview.py) через функцию
 * window.rpUpdateAvatars(dict), где dict — это объект вида
 * { "Имя Фамилия": "https://.../avatar.jpg" }.
 *
 * Аватары кликабельны: по клику открывается увеличенная копия поверх
 * страницы (lightbox). Закрывается кликом по фону или клавишей Escape.
 */
(function () {
    'use strict';

    // Локальный словарь аватаров. Заполняется из Python.
    window.rpAvatars = {};

    // Глобальная функция, которую вызывает Python через runJavaScript.
    window.rpUpdateAvatars = function (avatarsDict) {
        window.rpAvatars = avatarsDict || {};
        console.log('[RP Avatars] Обновлен словарь аватаров:', Object.keys(window.rpAvatars).length);
        processAllMessages();
    };

    /**
     * Проверяет, есть ли в блоке тег с именем персонажа (от хайлайтера
     * или стандартный strong/b), очищает его от ремарок и вставляет картинку.
     */
    function injectAvatar(container) {
        if (!container.matches('.ds-markdown-paragraph')) return;

        const nameNode = container.querySelector('.rp-character, strong, b');
        if (!nameNode) return;

        let rawName = nameNode.textContent.trim();

        let characterName = rawName.replace(/\([^)]*\)/g, '').replace(/:/g, '').trim();

        if (!characterName) return;

        if (!window.rpAvatars.hasOwnProperty(characterName)) return;

        if (container.querySelector('.rp-avatar')) return;

        const avatarUrl = window.rpAvatars[characterName];
        const img = document.createElement('img');
        img.src = avatarUrl;
        img.alt = characterName;
        img.className = 'rp-avatar';
        img.draggable = false;

        // Стили для позиционирования
        if (!container.classList.contains('rp-has-avatar')) {
            container.classList.add('rp-has-avatar');
        }
        container.insertBefore(img, container.firstChild);
    }

    function processAllMessages() {
        const paragraphs = document.querySelectorAll('.ds-markdown-paragraph');
        paragraphs.forEach(injectAvatar);
    }

    // Наблюдатель за новыми сообщениями и изменениями внутри них
    const observer = new MutationObserver((mutations) => {
        const affectedContainers = new Set();

        for (const mut of mutations) {
            if (mut.type === 'childList') {
                for (const node of mut.addedNodes) {
                    if (node.nodeType === 1) {
                        if (node.matches?.('.ds-markdown-paragraph')) {
                            affectedContainers.add(node);
                        }
                        const inner = node.querySelectorAll?.('.ds-markdown-paragraph');
                        if (inner) inner.forEach(c => affectedContainers.add(c));
                    }
                }
            }
            const targetContainer = mut.target.closest?.('.ds-markdown-paragraph');
            if (targetContainer) {
                affectedContainers.add(targetContainer);
            }
        }

        for (const container of affectedContainers) {
            injectAvatar(container);
        }
    });

    function ensureZoomStyles() {
        if (document.getElementById('rp-avatar-zoom-styles')) return;
        const style = document.createElement('style');
        style.id = 'rp-avatar-zoom-styles';
        style.textContent = `
            #rp-avatar-zoom {
                position: fixed !important;
                inset: 0 !important;
                z-index: 2147483647 !important;
                background: rgba(0, 0, 0, 0.85) !important;
                display: flex !important;
                align-items: center !important;
                justify-content: center !important;
                cursor: zoom-out !important;
                animation: rp-zoom-fade-in 0.15s ease-out !important;
                backdrop-filter: blur(2px);
            }
            #rp-avatar-zoom img {
                max-width: 80vw !important;
                max-height: 80vh !important;
                border-radius: 8px !important;
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.7) !important;
                border: 2px solid #555 !important;
                image-rendering: -webkit-optimize-contrast !important;
                background: #111 !important;
                object-fit: contain !important;
                animation: rp-zoom-pop-in 0.18s ease-out !important;
            }
            @keyframes rp-zoom-fade-in {
                from { opacity: 0; }
                to   { opacity: 1; }
            }
            @keyframes rp-zoom-pop-in {
                from { transform: scale(0.92); opacity: 0.7; }
                to   { transform: scale(1);    opacity: 1; }
            }
        `;
        document.head.appendChild(style);
    }

    function openAvatarZoom(src, alt) {
        ensureZoomStyles();
        const existing = document.getElementById('rp-avatar-zoom');
        if (existing) {
            const img = existing.querySelector('img');
            if (img) { img.src = src; img.alt = alt || ''; }
            return;
        }
        const overlay = document.createElement('div');
        overlay.id = 'rp-avatar-zoom';
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-label', alt || 'Аватар');

        const img = document.createElement('img');
        img.src = src;
        img.alt = alt || '';
        overlay.appendChild(img);

        overlay.addEventListener('click', closeAvatarZoom);
        document.body.appendChild(overlay);
    }

    function closeAvatarZoom() {
        const el = document.getElementById('rp-avatar-zoom');
        if (el) el.remove();
    }

    document.addEventListener('click', (e) => {
        const t = e.target;
        if (t && t.classList && t.classList.contains('rp-avatar')) {
            e.preventDefault();
            e.stopPropagation();
            openAvatarZoom(t.src, t.alt);
        }
    }, true);

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') closeAvatarZoom();
    });

    function start() {
        // Внедряем стили для аватаров
        if (!document.getElementById('rp-avatar-styles')) {
            const style = document.createElement('style');
            style.id = 'rp-avatar-styles';
            style.textContent = `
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
                    border: 2px solid #555 !important;
                    border-radius: 4px;
                    cursor: zoom-in !important;
                    user-select: none !important;
                    z-index: 1 !important;
                    transition: transform 0.15s ease-out,
                                border-color 0.15s ease-out,
                                box-shadow 0.15s ease-out !important;
                }
                .rp-avatar:hover {
                    transform: translateY(-50%) scale(1.12) !important;
                    border-color: #888 !important;
                    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.6) !important;
                    z-index: 2 !important;
                }
            `;
            document.head.appendChild(style);
        }

        processAllMessages();
        observer.observe(document.body, { childList: true, subtree: true });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start);
    } else {
        start();
    }
})();