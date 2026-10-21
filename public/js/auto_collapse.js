(function() {
    'use strict';

    // Функция для сворачивания отдельного блока мыслей
    function collapseThinkBlock(block) {
        const content = block.querySelector('.ds-think-content');
        if (!content) return false;
        if (block.hasAttribute('data-think-collapsed')) return false;

        // Если заголовок не нашли — не рискуем скрывать весь контейнер.
        const header = content.querySelector('._5ab5d64') || content.firstElementChild;
        if (!header) return false;

        // Скрываем только то, что идёт после заголовка, заголовок остаётся видимым.
        let el = header.nextElementSibling;
        while (el) {
            el.style.display = 'none';
            el = el.nextElementSibling;
        }

        header.style.cursor = 'pointer';
        header.addEventListener('click', (e) => {
            e.stopPropagation();
            const currentContent = block.querySelector('.ds-think-content');
            if (!currentContent) return;
            const currentHeader = currentContent.querySelector('._5ab5d64') || currentContent.firstElementChild;
            if (!currentHeader) return;

            const firstSibling = currentHeader.nextElementSibling;
            const isHidden = firstSibling && firstSibling.style.display === 'none';

            let cur = currentHeader.nextElementSibling;
            while (cur) {
                cur.style.display = isHidden ? '' : 'none';
                cur = cur.nextElementSibling;
            }
        });

        block.setAttribute('data-think-collapsed', 'true');
        return true;
    }

    // Обработка всех существующих блоков
    function processAllThinkBlocks() {
        const thinkBlocks = document.querySelectorAll('._74c0879');
        thinkBlocks.forEach(collapseThinkBlock);
    }

    // Наблюдатель за динамически добавляемыми блоками
    const observer = new MutationObserver((mutations) => {
        let shouldProcess = false;
        for (const mutation of mutations) {
            if (mutation.type === 'childList') {
                for (const node of mutation.addedNodes) {
                    if (node.nodeType === 1) {
                        // Проверяем сам добавленный узел
                        if (node.matches && node.matches('._74c0879')) {
                            collapseThinkBlock(node);
                            shouldProcess = true;
                        }
                        // Проверяем вложенные узлы
                        const innerBlocks = node.querySelectorAll && node.querySelectorAll('._74c0879');
                        if (innerBlocks && innerBlocks.length) {
                            innerBlocks.forEach(collapseThinkBlock);
                            shouldProcess = true;
                        }
                    }
                }
            }
        }
        // Небольшая задержка для подстраховки (например, если контент подгружается позже)
        if (shouldProcess) {
            setTimeout(processAllThinkBlocks, 200);
        }
    });

    // Запуск после загрузки страницы
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            processAllThinkBlocks();
            observer.observe(document.body, { childList: true, subtree: true });
        });
    } else {
        processAllThinkBlocks();
        observer.observe(document.body, { childList: true, subtree: true });
    }
})();