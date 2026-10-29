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
 */
(function () {
    'use strict';

    // Локальный словарь аватаров. Заполняется из Python.
    window.rpAvatars = {};

    // Глобальная функция, которую вызывает Python через runJavaScript.
    window.rpUpdateAvatars = function (avatarsDict) {
        window.rpAvatars = avatarsDict || {};
        console.log('[RP Avatars] Обновлен словарь аватаров:', Object.keys(window.rpAvatars).length);
        // Пересканируем уже существующие сообщения на случай, если
        // словарь обновился с задержкой.
        processAllMessages();
    };

    /**
     * Проверяет, есть ли в блоке тег с именем персонажа (от хайлайтера
     * или стандартный strong/b), очищает его от ремарок и вставляет картинку.
     */
    function injectAvatar(container) {
        // Работаем только с параграфами
        if (!container.matches('.ds-markdown-paragraph')) return;

        // Ищем ноду с именем: .rp-character (от syntax_highlighter.js)
        // или strong/b (на случай, если хайлайтер отключен)
        const nameNode = container.querySelector('.rp-character, strong, b');
        if (!nameNode) return;

        // Получаем грязный текст: "Томас Шелби (тихо):"
        let rawName = nameNode.textContent.trim();

        // Очищаем имя:
        // 1. Удаляем всё в скобках: "(тихо)" -> ""
        // 2. Удаляем двоеточия: ":" -> ""
        // 3. Убираем лишние пробелы по краям
        let characterName = rawName.replace(/\([^)]*\)/g, '').replace(/:/g, '').trim();

        if (!characterName) return;

        // Проверяем, есть ли такой персонаж в словаре (теперь ключ "Томас Шелби")
        if (!window.rpAvatars.hasOwnProperty(characterName)) return;

        // Не вставляем повторно
        if (container.querySelector('.rp-avatar')) return;

        const avatarUrl = window.rpAvatars[characterName];
        const img = document.createElement('img');
        img.src = avatarUrl;
        img.alt = characterName;
        img.className = 'rp-avatar';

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
                // Если добавились новые элементы (например, целый параграф)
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
            // ВАЖНО: если изменения произошли ВНУТРИ параграфа (например,
            // syntax_highlighter.js только что заменил текст на <span>)
            const targetContainer = mut.target.closest?.('.ds-markdown-paragraph');
            if (targetContainer) {
                affectedContainers.add(targetContainer);
            }
        }

        // Обрабатываем все затронутые параграфы
        for (const container of affectedContainers) {
            injectAvatar(container);
        }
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
                    pointer-events: none !important;
                    z-index: 1 !important;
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