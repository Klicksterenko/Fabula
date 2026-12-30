"""Поиск и клик по кнопке регенерации через DOM (JavaScript)."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView


class RegenerateClicker:
    """Ищет кнопку регенерации у последнего ответа и кликает по ней через JS."""

    def __init__(self, web_view: QWebEngineView) -> None:
        self._web_view = web_view
        self._pending_callback = None

    def regenerate(self, callback=None) -> None:
        self._pending_callback = callback

        # Аккуратно докручиваем скролл-контейнер вниз, только если нужно
        scroll_js = """
        (function() {
            const assistants = document.querySelectorAll('.ds-assistant-message-main-content');
            if (assistants.length > 0) {
                const last = assistants[assistants.length - 1];
                const rect = last.getBoundingClientRect();
                // Если сообщение уже в пределах вьюпорта — не трогаем скролл
                if (rect.bottom > 0 && rect.top < window.innerHeight) {
                    return 'already-visible';
                }
            }
            const containers = [document.scrollingElement, document.body, ...document.querySelectorAll('*')];
            for (const el of containers) {
                if (!el || el.scrollHeight <= el.clientHeight + 20) continue;
                const style = getComputedStyle(el);
                if (style.overflowY === 'auto' || style.overflowY === 'scroll') {
                    el.scrollTop = el.scrollHeight;
                }
            }
            window.scrollTo(0, document.body.scrollHeight);
            return 'scrolled';
        })();
        """
        self._web_view.page().runJavaScript(scroll_js)
        QTimer.singleShot(150, self._click_regenerate)

    def _click_regenerate(self) -> None:
        js = """
        (function() {
            const assistants = Array.from(
                document.querySelectorAll('.ds-assistant-message-main-content')
            );
            if (assistants.length === 0) {
                return {ok: false, reason: 'no-assistant-message'};
            }
            const lastAssistant = assistants[assistants.length - 1];
            const assistantRect = lastAssistant.getBoundingClientRect();

            // 1. Строго ищем специфичную иконку регенерации: ОБА класса вместе
            let iconSpans = Array.from(document.querySelectorAll('span._3ec07d9._2d88257'));

            // Иногда порядок классов или набор может отличаться — ищем по одному _2d88257
            if (iconSpans.length === 0) {
                iconSpans = Array.from(document.querySelectorAll('span._2d88257'));
            }

            // Превращаем найденные иконки в кнопки
            let candidates = iconSpans
                .map(span => span.closest('div[role="button"].ds-button, button'))
                .filter(Boolean);

            // Убираем дубликаты
            candidates = Array.from(new Set(candidates));

            // Оставляем только те, что относятся к последнему сообщению / находятся ниже него
            candidates = candidates.filter(btn => {
                const r = btn.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) return false; // скрытые
                return r.top >= assistantRect.top - 60;
            });

            if (candidates.length === 0) {
                // Диагностика: собираем все кнопки рядом с последним сообщением
                const allBtns = Array.from(document.querySelectorAll('div[role="button"].ds-button, button'))
                    .map(b => {
                        const r = b.getBoundingClientRect();
                        const spans = Array.from(b.querySelectorAll('span'))
                            .map(s => s.className).join(' | ');
                        return {
                            cls: b.className,
                            aria: b.getAttribute('aria-label') || '',
                            title: b.getAttribute('title') || '',
                            disabled: b.getAttribute('aria-disabled'),
                            top: Math.round(r.top),
                            left: Math.round(r.left),
                            spans: spans
                        };
                    })
                    .filter(b => b.top >= assistantRect.top - 60)
                    .slice(-15);
                return {ok: false, reason: 'regenerate-button-not-found', nearby: allBtns};
            }

            // Берём последнюю подходящую (ближайшую к последнему сообщению)
            const btn = candidates[candidates.length - 1];

            if (btn.getAttribute('aria-disabled') === 'true' || btn.disabled === true) {
                return {ok: false, reason: 'button-disabled', cls: btn.className};
            }

            // Кликаем с полной эмуляцией событий
            try {
                const target = btn.querySelector('span._2d88257') || btn;
                btn.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true}));
                btn.dispatchEvent(new MouseEvent('mousedown', {bubbles: true}));
                btn.dispatchEvent(new PointerEvent('pointerup', {bubbles: true}));
                btn.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
                btn.click();
            } catch (e) {
                return {ok: false, reason: 'click-error', error: String(e)};
            }

            return {ok: true, reason: 'clicked', cls: btn.className};
        })();
        """
        self._web_view.page().runJavaScript(js, self._on_js_result)

    def _on_js_result(self, result) -> None:
        cb = self._pending_callback
        self._pending_callback = None
        print(f"[RegenerateClicker] JS result: {result}")
        if cb:
            cb(bool(result and result.get("ok")))
