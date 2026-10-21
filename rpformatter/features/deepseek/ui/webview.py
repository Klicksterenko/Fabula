"""Встроенный WebView DeepSeek с постоянным профилем и мостом.

:class:`DeepSeekWebContainer` — публичное лицо всей фичи. Снаружи с
ним работают четыре метода: :meth:`~DeepSeekWebContainer.navigate`,
:meth:`~DeepSeekWebContainer.apply_preferences`,
:meth:`~DeepSeekWebContainer.send_text`,
:meth:`~DeepSeekWebContainer.regenerate_response`. Плюс
:meth:`~DeepSeekWebContainer.open_devtools` для отладки.

Внутри контейнер склеивает шесть сервисов фичи:

- :func:`~rpformatter.features.deepseek.services.web_profile.create_deepseek_profile`
  — постоянный профиль с cookies.
- :class:`~rpformatter.features.deepseek.services.world_state_bridge.WorldStateBridge`
  — мост JS → Python для мета-блока.
- :func:`~rpformatter.features.deepseek.services.bridge_installer.install_bridge`
  — установка JS-обёртки моста.
- :class:`~rpformatter.features.deepseek.services.js_loader.JsLoader`
  — загрузка и инъекция скриптов.
- :class:`~rpformatter.features.deepseek.services.text_sender.TextSender`
  — отправка текста в чат.
- :class:`~rpformatter.features.deepseek.services.regenerate_clicker.RegenerateClicker`
  — перегенерация через поиск иконки.

Жизненный цикл страницы: при первой загрузке (``loadFinished``) мост
устанавливается, JS-скрипты инъецируются, применяется размер шрифта.
После этого контейнер готов к работе.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl, QTimer
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget

from rpformatter.app.theme import CHAT_QSS
from ..domain.resources import js_dir, regenerate_template_path
from ..services.bridge_installer import install_bridge
from ..services.js_loader import JsLoader
from ..services.regenerate_clicker import RegenerateClicker
from ..services.repetition_guard import RepetitionGuard
from ..services.text_sender import TextSender
from ..services.web_profile import create_deepseek_profile
from ..services.world_state_bridge import WorldStateBridge


class DeepSeekWebContainer(QWidget):
    """Встроенный WebView для DeepSeek с постоянным профилем.

    Виджет не имеет собственной логики — только склеивает профиль,
    мост, загрузчик скриптов и два сервиса (отправка и регенерация).
    Всё, что можно вынести в отдельный модуль, вынесено: контейнер
    остаётся читаемым и меняется только при добавлении нового
    сервиса.
    """

    def __init__(self, parent: QWidget | None = None):
        """Создаёт контейнер и все вложенные сервисы.

        Профиль и страница создаются сразу — они нужны для регистрации
        моста. Мост и его JS-обёртка ставятся позже, при первой
        загрузке страницы.

        Args:
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self._last_url: QUrl | None = None
        self._web_font_size_px = 18

        profile = create_deepseek_profile(self)
        page = QWebEnginePage(profile, self)

        self.web_view = QWebEngineView(self)
        self.web_view.setPage(page)
        self.web_view.setMinimumHeight(280)
        self.web_view.setZoomFactor(1.25)

        self._bridge = WorldStateBridge()
        self._channel = QWebChannel()
        self._channel.registerObject("pythonBridge", self._bridge)
        self.web_view.page().setWebChannel(self._channel)

        # Публичное имя — им пользуются снаружи
        self.world_state_bridge = self._bridge

        self._js_loader = JsLoader(js_dir())
        self._text_sender = TextSender(self.web_view, self._js_loader)
        self._regenerate = RegenerateClicker(
            self.web_view, regenerate_template_path()
        )

        self.web_view.loadFinished.connect(self._on_page_loaded)

        web_frame = QWidget()
        web_frame.setObjectName("rp_webview_frame")
        web_frame.setStyleSheet(CHAT_QSS)
        wf_layout = QVBoxLayout(web_frame)
        wf_layout.setContentsMargins(0, 0, 0, 0)
        wf_layout.setSpacing(0)
        wf_layout.addWidget(self.web_view)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(web_frame, stretch=1)

        self._guard = RepetitionGuard(window_size=150, ngram_size=3, threshold=5)
        self._bridge.textStreamReceived.connect(self._on_text_stream)

    # ------------------------------ жизненный цикл страницы

    def _on_page_loaded(self, ok: bool) -> None:
        """Реагирует на завершение загрузки страницы.

        При неудачной загрузке (ошибка сети, отменённый переход) метод
        ничего не делает — следующий ``loadFinished`` (успешный)
        отработает как обычно.

        Порядок шагов важен: сначала устанавливается мост, потом
        инъецируются скрипты, потом применяется размер шрифта. Если
        поменять местами установку моста и инъекцию, ``meta_parser.js``
        вызовет несуществующую функцию.

        Args:
            ok: Флаг успеха загрузки от ``loadFinished``.
        """
        if not ok:
            return
        install_bridge(self.web_view)
        self._inject_scripts()
        self._apply_web_font_size()

    def _inject_scripts(self) -> None:
        """Инъецирует все JS-скрипты из ``public/js`` по очереди.

        Порядок соответствует алфавитному порядку файлов — это
        соглашение фичи (см.
        :meth:`~rpformatter.features.deepseek.services.js_loader.JsLoader.load_all`).
        """
        for script in self._js_loader.load_all():
            self.web_view.page().runJavaScript(script)

    # ------------------------------ публичный API

    def navigate(self, url: str | QUrl) -> None:
        """Переходит на указанный URL.

        Игнорирует пустой URL — это защита от случайного вызова без
        валидного адреса (например, когда у сеттинга не задан чат и
        по какой-то причине не подставился URL по умолчанию).

        Args:
            url: Адрес чата DeepSeek как строка или
                :class:`~PySide6.QtCore.QUrl`.
        """
        qurl = QUrl(url) if not isinstance(url, QUrl) else url
        if qurl.isEmpty():
            return
        self._last_url = qurl
        self.web_view.load(qurl)

    def apply_preferences(self, prefs) -> None:
        """Применяет пользовательские настройки зума и шрифта.

        Args:
            prefs: Снимок
                :class:`~rpformatter.core.stores.app_preferences_store.AppPreferences`.
                Берутся два поля: ``deepseek_zoom`` и
                ``deepseek_font_size_px``.
        """
        self.web_view.setZoomFactor(prefs.deepseek_zoom)
        self._web_font_size_px = prefs.deepseek_font_size_px
        self._apply_web_font_size()

    def send_text(self, text: str, callback=None) -> None:
        """Отправляет текст в чат DeepSeek.

        Делегирует в
        :class:`~rpformatter.features.deepseek.services.text_sender.TextSender`.

        Args:
            text: Текст для отправки.
            callback: Функция ``callback(success: bool)`` или ``None``.
        """
        self._guard.reset()
        self._text_sender.send(text, callback)

    def regenerate_response(self, callback=None) -> None:
        """Перегенерирует последний ответ DeepSeek.

        Делегирует в
        :class:`~rpformatter.features.deepseek.services.regenerate_clicker.RegenerateClicker`.

        Args:
            callback: Функция ``callback(success: bool)`` или ``None``.
        """
        self._regenerate.regenerate(callback)

    def open_devtools(self) -> None:
        """Открывает Web Inspector в отдельном окне.

        Создаёт :class:`~PySide6.QtWidgets.QMainWindow` с отдельным
        :class:`~PySide6.QtWebEngineWidgets.QWebEngineView`, куда
        перенаправляет ``setDevToolsPage``. Окно не удаляется при
        закрытии — сохраняется как ``self._dev_tools_window``, чтобы
        не пересоздавать при повторных вызовах.

        Используется для отладки JS-скриптов и селекторов, привязанных
        к вёрстке DeepSeek.
        """
        self._dev_tools_window = QMainWindow()
        self._dev_tools_view = QWebEngineView()
        self.web_view.page().setDevToolsPage(self._dev_tools_view.page())
        self._dev_tools_window.setCentralWidget(self._dev_tools_view)
        self._dev_tools_window.setWindowTitle("Web Inspector")
        self._dev_tools_window.resize(800, 600)
        self._dev_tools_window.setAttribute(
            Qt.WidgetAttribute.WA_DeleteOnClose, False
        )
        self._dev_tools_window.show()

    # ------------------------------ внутреннее

    def _on_text_stream(self, text: str) -> None:
        """Обрабатывает новый текст из WebView.

        Вызывается каждый раз, когда MutationObserver замечает
        изменения в DOM.

        Args:
            text: Полный текст текущего сообщения.
        """
        if self._guard.process_new_text(text):
            print("[RP Guard] Зацикливание! Останавливаем и корректируем.")
            self._stop_generation()
            self._guard.reset()

            # Не пытаемся удалить сообщение, а сразу шлём корректировку
            QTimer.singleShot(1000, self._inject_correction_prompt)

    def _inject_correction_prompt(self) -> None:
        # Этот текст должен быть достаточно резким, чтобы сбить паттерн
        correction_text = (
            "[OOC: СТОП. Предыдущий ответ сломался, пошёл повтор. "
            "Забудь последние 2 абзаца. Продолжай историю с этого момента, "
            "но пиши нормальными, полными предложениями. Без рубленых фраз.]"
        )
        self._text_sender.send(correction_text, callback=self._on_correction_sent)

    def _on_correction_sent(self, success: bool) -> None:
        if success:
            print("[RP Guard] Корректирующий промпт отправлен. Ждём новый ответ.")

    def _auto_regenerate(self) -> None:
        """Запускает перегенерацию ответа."""
        print("[RP Guard] Запуск перегенерации...")
        self._regenerate.regenerate(callback=self._on_regeneration_done)

    def _on_regeneration_done(self, success: bool) -> None:
        """Колбэк после попытки клика по кнопке регенерации."""
        if success:
            print("[RP Guard] Регенерация успешно запущена.")
        else:
            print("[RP Guard] ОШИБКА: Не удалось найти кнопку регенерации. Возможно, селектор устарел или DeepSeek заблокировал кнопку.")

    def _stop_generation(self) -> None:
        """Программно нажимает кнопку остановки генерации в DeepSeek.

        Ищет кнопку Stop по специфичным атрибутам или иконке.
        Если кнопка не найдена, пытается отправить событие Escape.
        """
        stop_js = """
                (function() {
                    const stopBtn = document.querySelector('div[role="button"].ds-button--circle');

                    if (stopBtn) {
                        stopBtn.click();
                        console.log('[RP] Нажата кнопка Stop');
                    } else {
                        console.log('[RP] Кнопка Stop не найдена. Пробуем отправить Escape.');
                        document.dispatchEvent(new KeyboardEvent('keydown', {'key': 'Escape'}));
                    }
                })();
                """
        self.web_view.page().runJavaScript(stop_js)

    def _apply_web_font_size(self) -> None:
        """Обновляет CSS-переменную ``--custom-font-size`` на странице.

        Размер шрифта сообщений управляется CSS-переменной, которую
        страница DeepSeek читает через свои стили. Меняем её значение
        из JS — сам контент остаётся нетронутым, но рендерится с
        заданным размером.
        """
        js = (
            "document.documentElement.style.setProperty("
            f"'--custom-font-size', '{self._web_font_size_px}px');"
        )
        self.web_view.page().runJavaScript(js)
