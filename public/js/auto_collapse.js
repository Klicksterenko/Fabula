(function() {
    'use strict';

    // Функция для сворачивания отдельного блока мыслей
    function collapseThinkBlock(block) {
        const content = block.querySelector('.ds-think-content');
        if (!content) return false;
        if (block.hasAttribute('data-think-collapsed')) return false;

        const header = block.querySelector('._5ab5d64');

        // Если заголовок внутри content — скрываем только элементы после заголовка
        if (header && content.contains(header)) {
            let el = header.nextElementSibling;
            while (el) {
                el.style.display = 'none';
                el = el.nextElementSibling;
            }
        } else {
            // Иначе скрываем сам контейнер контента
            content.style.display = 'none';
        }

        if (header) {
            header.style.cursor = 'pointer';
            header.addEventListener('click', (e) => {
                e.stopPropagation();
                const currentContent = block.querySelector('.ds-think-content');
                if (!currentContent) return;

                const isHidden = currentContent.style.display === 'none' ||
                                 (header.nextElementSibling && header.nextElementSibling.style.display === 'none');

                if (header && currentContent.contains(header)) {
                    let el = header.nextElementSibling;
                    while (el) {
                        el.style.display = isHidden ? '' : 'none';
                        el = el.nextElementSibling;
                    }
                } else {
                    currentContent.style.display = isHidden ? '' : 'none';
                }
            });
        }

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