"""Встроенный WebView DeepSeek с постоянным профилем и мостом.

:class:`DeepSeekWebContainer` — публичное лицо всей фичи. Снаружи с
ним работают методы:

- :meth:`~DeepSeekWebContainer.navigate` — переход в чат.
- :meth:`~DeepSeekWebContainer.apply_preferences` — зум и шрифт.
- :meth:`~DeepSeekWebContainer.send_text` — отправка игрового
  сообщения.
- :meth:`~DeepSeekWebContainer.regenerate_response` —
  перегенерация.
- :meth:`~DeepSeekWebContainer.set_inter_response_policy` — политика
  реакции на межответные повторы.
- :meth:`~DeepSeekWebContainer.open_devtools` — отладка.

Внутри контейнер склеивает сервисы фичи:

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
- :class:`~rpformatter.features.deepseek.services.repetition_guard.RepetitionGuard`
  — детектор зацикливания внутри одного ответа.
- :class:`~rpformatter.features.deepseek.services.inter_response_guard.InterResponseGuard`
  — детектор повторов между разными ответами.

**Про защиту от повторов.** Работают два независимых механизма:
``RepetitionGuard`` ловит зацикливание внутри одного текущего ответа
(например, когда модель пишет одно и то же предложение 5 раз подряд).
``InterResponseGuard`` ловит ситуацию, когда модель повторяет фрагмент
из *предыдущих* ответов. Для второго механизма приложение собирает
N-граммы (последовательности из 8 слов) всех прошлых ответов и
проверяет на лету, не появилась ли такая же N-грамма в новом тексте.

**Про межответную политику.** Если ``InterResponseGuard`` нашёл
повтор, срабатывает :attr:`_inter_repetition_policy`:

- ``"off"`` — игнорировать (для отладки).
- ``"regenerate"`` — остановить генерацию и нажать «Regenerate».
- ``"warn"`` — остановить генерацию и запомнить предупреждение.
  При следующем :meth:`send_text` блок ``[ Warning: ... ]`` будет
  добавлен в начало сообщения пользователя.

Жизненный цикл страницы: при первой загрузке (``loadFinished``) мост
устанавливается, JS-скрипты инъецируются, применяется размер шрифта.
После этого контейнер готов к работе.
"""

from __future__ import annotations

import json

from PySide6.QtCore import Qt, QUrl, QTimer, Signal
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget

from rpformatter.app.theme import CHAT_QSS
from ..domain.resources import js_dir
from ..services.bridge_installer import install_bridge
from ..services.js_loader import JsLoader
from ..services.regenerate_clicker import RegenerateClicker
from ..services.text_sender import TextSender
from ..services.web_profile import create_deepseek_profile
from ..services.world_state_bridge import WorldStateBridge


class DeepSeekWebContainer(QWidget):
    """Встроенный WebView для DeepSeek с постоянным профилем.

    Виджет не имеет собственной бизнес-логики — только склеивает
    профиль, мост, загрузчик скриптов и сервисы. Всё, что можно
    вынести в отдельный модуль, вынесено: контейнер остаётся
    читаемым и меняется только при добавлении нового сервиса.
    """

    chat_history_updated = Signal(list)
    chat_stream_updated = Signal(str)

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
        self._pending_avatars: dict[str, str] = {}

        profile = create_deepseek_profile(self)
        page = QWebEnginePage(profile, self)

        self.web_view = QWebEngineView(self)
        interceptor_path = js_dir() / "history_interceptor.js"
        if interceptor_path.exists() and not profile.scripts().find("rp_history_interceptor"):
            script = QWebEngineScript()
            script.setName("rp_history_interceptor")
            script.setSourceCode(interceptor_path.read_text(encoding="utf-8"))
            script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
            script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
            script.setRunsOnSubFrames(False)
            profile.scripts().insert(script)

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
        self._regenerate = RegenerateClicker(self.web_view)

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

        self._bridge.textStreamReceived.connect(self._on_text_stream)

        self._bridge.chatHistoryReceived.connect(self._on_chat_history)
        self._chat_session_id: str = ""
        self._chat_messages: list[dict] = []
        self._pending_user_message: dict | None = None

        # Состояние recovery-машины.
        self._loop_handling_in_progress = False
        self._recovery_attempts = 0

        # Auto-nudge (conflict anchor). 0 — выключено.
        self._auto_nudge_interval = 0
        self._messages_since_nudge = 0

        # Межответная проверка
        self._last_content_text: str = ""
        self._inter_repetition_policy: str = "warn"  # "off" | "regenerate" | "warn"
        self._pending_warning: str = ""

    # ------------------------------ жизненный цикл страницы

    def _on_page_loaded(self, ok: bool) -> None:
        """Реагирует на завершение загрузки страницы.

        При неудачной загрузке (ошибка сети, отменённый переход) метод
        ничего не делает — следующий ``loadFinished`` (успешный)
        отработает как обычно.

        Порядок шагов важен: сначала устанавливается мост, потом
        инъецируются скрипты, потом применяется размер шрифта.
        Если поменять местами установку моста и инъекцию, ``meta_parser.js``
        вызовет несуществующую функцию.

        Args:
            ok: Флаг успеха загрузки от ``loadFinished``.
        """
        if not ok:
            return
        install_bridge(self.web_view)
        self._inject_scripts()
        self._apply_web_font_size()

        if self._pending_avatars:
            self.update_avatars(self._pending_avatars)

    def _inject_scripts(self) -> None:
        """Инъецирует все JS-скрипты из ``public/js`` по очереди.

        Порядок соответствует алфавитному порядку файлов — это
        соглашение фичи (см.
        :meth:`~rpformatter.features.deepseek.services.js_loader.JsLoader.load_all`).
        """
        black_list = ['history_interceptor.js']
        for script in self._js_loader.load_all(black_list):
            self.web_view.page().runJavaScript(script)

    # ------------------------------ публичный API

    def navigate(self, url: str | QUrl) -> None:
        """Переходит на указанный URL и начинает новую сессию.

        Сбрасывает накопленную историю повторов, чтобы новый чат
        начинался с чистого листа. Игнорирует пустой URL — это защита
        от случайного вызова без валидного адреса.

        Args:
            url: Адрес чата DeepSeek как строка или
                :class:`~PySide6.QtCore.QUrl`.
        """
        qurl = QUrl(url) if not isinstance(url, QUrl) else url
        if qurl.isEmpty():
            return
        self._last_url = qurl

        # При переходе на новый чат полностью очищаем историю
        self._last_content_text = ""
        self._pending_warning = ""
        self._chat_session_id = ""
        self._chat_messages = []
        self._pending_user_message = None

        self.chat_history_updated.emit([])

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

    def update_avatars(self, avatars: dict[str, str]) -> None:
        """Обновляет словарь аватаров в JS-контексте WebView.

        Вызывается из главного окна при смене сеттинга или после
        сохранения настроек, если изменились ссылки на аватарки.

        Args:
            avatars: Словарь вида { "Имя Фамилия": "url" }.
        """
        self._pending_avatars = avatars
        js_avatars = json.dumps(avatars, ensure_ascii=False)
        js = f"if (window.rpUpdateAvatars) {{ window.rpUpdateAvatars({js_avatars}); }}"
        self.web_view.page().runJavaScript(js)

    def send_text(self, text: str, callback=None) -> None:
        """Отправляет текст в чат DeepSeek, добавляя отложенное предупреждение.

        Если в прошлой генерации сработал ``InterResponseGuard`` в
        режиме ``warn``, в начало текста добавляется блок
        ``[ Warning: ... ]``. После отправки предупреждение очищается.

        Перед отправкой предыдущий ответ (если он был) индексируется
        в ``InterResponseGuard`` для поиска будущих повторов.

        Args:
            text: Текст для отправки.
            callback: Функция ``callback(success: bool)`` или ``None``.
        """
        if self._pending_warning:
            text = self._pending_warning + "\n\n" + text
            self._pending_warning = ""

        # Добавляем предыдущий ответ в историю (индексируем его N-граммы)
        if self._last_content_text:
            self._upsert_streamed_assistant_message(self._last_content_text)
            self._last_content_text = ""

        if text.strip():
            user_text = text.strip()

            # Запоминаем последнюю подтверждённую запись активной ветки.
            base_last_id = next(
                (
                    message.get("id")
                    for message in reversed(self._chat_messages)
                    if message.get("id") is not None
                ),
                None,
            )

            base_count = len(self._chat_messages)

            parent_id = (
                self._chat_messages[-1].get("id")
                if self._chat_messages else None
            )

            self._chat_messages.append({
                "id": None,
                "parent_id": parent_id,
                "role": "user",
                "content": user_text,
                "thinking": "",
                "inserted_at": None,
            })

            self._pending_user_message = {
                "session_id": self._chat_session_id,
                "base_last_id": base_last_id,
                "base_count": base_count,
                "content": user_text,
            }

            print(
                f"[RP History Python] Ожидание фиксации сообщения: "
                f"base_id={base_last_id}, base_count={base_count}"
            )

        self.chat_history_updated.emit(self.get_all_messages())

        self._text_sender.send(text, callback)

    def _on_chat_history(self, payload: dict) -> None:
        session_id = payload.get("session_id") or ""
        msgs = payload.get("messages")

        if not isinstance(msgs, list) or not msgs:
            return

        new_messages = [dict(m) for m in msgs]

        source = payload.get("source", "unknown")

        pending = self._pending_user_message

        if pending:
            pending_session = pending.get("session_id")

            # Ожидание относится только к текущему чату.
            if (
                    pending_session
                    and session_id
                    and pending_session != session_id
            ):
                self._pending_user_message = None

            else:
                incoming_last_id = new_messages[-1].get("id")

                # Проверяем, не прислал ли источник ту же старую ветку,
                # которая существовала до отправки пользовательского сообщения.
                same_old_branch = (
                        incoming_last_id == pending.get("base_last_id")
                        and len(new_messages) <= pending.get("base_count", 0)
                )

                if same_old_branch:
                    print(
                        f"[RP History Python] Отложен устаревший снимок "
                        f"из {source}: "
                        f"last_id={incoming_last_id}, "
                        f"messages={len(new_messages)}. "
                        f"Ожидаем обновления активной ветки."
                    )
                    return

                # Получили снимок с продвижением ветки.
                self._pending_user_message = None

        if (
                source != "IndexedDB"
                and session_id
                and session_id == self._chat_session_id
                and len(new_messages) < len(self._chat_messages)
        ):
            print(
                f"[RP History Python] Игнорирован неполный снимок из {source}: "
                f"{len(new_messages)} < {len(self._chat_messages)} сообщ."
            )
            return

        # Защита от повторного получения идентичного снимка.
        if (
                session_id == self._chat_session_id
                and new_messages == self._chat_messages
        ):
            return

        self._chat_session_id = session_id
        self._chat_messages = new_messages

        self._last_content_text = ""

        source = payload.get("source", "unknown")

        print(f"[RP History Python] История обновлена из {source}: {len(self._chat_messages)} сообщ.")

        self.chat_history_updated.emit(self.get_all_messages())

    def get_all_messages(self) -> list[dict]:
        """Возвращает актуальный список всех сообщений активной ветки диалога."""
        result = [dict(m) for m in self._chat_messages]
        live = self._last_content_text.strip()
        if live:
            if result and result[-1].get("role") == "assistant":
                result[-1]["content"] = live
            else:
                result.append({
                    "id": None,
                    "parent_id": result[-1]["id"] if result else None,
                    "role": "assistant",
                    "content": live,
                    "thinking": "",
                    "inserted_at": None,
                })
        return result

    def _upsert_streamed_assistant_message(self, content: str) -> None:
        text = content.strip()
        if not text:
            return
        if self._chat_messages and self._chat_messages[-1].get("role") == "assistant" and self._chat_messages[-1].get("id") is None:
            self._chat_messages[-1]["content"] = text
        else:
            self._chat_messages.append({
                "id": None,
                "parent_id": self._chat_messages[-1]["id"] if self._chat_messages else None,
                "role": "assistant",
                "content": text,
                "thinking": "",
                "inserted_at": None,
            })

    def regenerate_response(self, callback=None) -> None:
        """Перегенерирует последний ответ DeepSeek.

        Делегирует в
        :class:`~rpformatter.features.deepseek.services.regenerate_clicker.RegenerateClicker`.

        Args:
            callback: Функция ``callback(success: bool)`` или ``None``.
        """
        self._regenerate.regenerate(callback)

    def set_inter_response_policy(self, policy: str) -> None:
        """Устанавливает политику реакции на межответные повторы.

        Args:
            policy: "off" — игнорировать, "regenerate" — остановить и
                перегенерировать, "warn" — остановить и добавить
                предупреждение в следующее сообщение.

        Raises:
            ValueError: Если передан неизвестный тип политики.
        """
        if policy not in ("off", "regenerate", "warn"):
            raise ValueError(f"Unknown policy: {policy}")
        self._inter_repetition_policy = policy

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

    # ------------------------------ обработка потоков

    def _on_text_stream(self, text: str) -> None:
        """Принимает актуальный текст генерируемого ответа."""

        self._last_content_text = text
        self.chat_stream_updated.emit(text)

    def _handle_inter_response_repetition(self, match) -> None:
        """Реакция на межответный повтор.

        Останавливает генерацию и в зависимости от политики:
        - "regenerate": запускает перегенерацию.
        - "warn": сохраняет предупреждение для следующего сообщения.
        """
        if self._loop_handling_in_progress:
            return

        self._loop_handling_in_progress = True
        self._recovery_attempts += 1
        print(
            f"[RP Guard] Inter-response repetition detected: "
            f"{match.word_count} words matched -> '{match.matched_text}'"
        )

        self._stop_generation()

        if self._inter_repetition_policy == "regenerate":
            QTimer.singleShot(700, self._attempt_regenerate)
        else:  # "warn"
            self._pending_warning = (
                f"[ Warning: в твоём предыдущем ответе обнаружен дословный "
                f"повтор фрагмента ({match.word_count} слов) из более "
                f"раннего ответа. Избегай повторений, перефразируй или "
                f"продвинь сюжет вперёд. ]"
            )
            QTimer.singleShot(2000, self._end_recovery)

    def _handle_loop(self, source: str, details: dict | None) -> None:
        """Реакция на обнаруженное зацикливание.

        Логика эскалации:
        - Первая попытка — Stop + Regenerate (не засоряет чат).
        - Вторая попытка — Stop + Correction prompt (OOC).
        - Если Regenerate не удался (OpenCV не нашёл кнопку) —
          сразу Correction prompt.
        """
        if self._loop_handling_in_progress:
            return
        self._loop_handling_in_progress = True
        self._recovery_attempts += 1
        print(f"[RP Guard] Loop #{self._recovery_attempts} in {source}: {details}")

        self._stop_generation()

        if self._recovery_attempts >= 2:
            QTimer.singleShot(700, self._escalate_to_correction)
        else:
            QTimer.singleShot(700, self._attempt_regenerate)

    def _attempt_regenerate(self) -> None:
        """Сбрасывает состояние guard'ов и запускает перегенерацию."""
        self._last_content_text = ""
        self._regenerate.regenerate(callback=self._on_regen_result)

    def _on_regen_result(self, success: bool) -> None:
        """Колбэк после попытки клика по кнопке регенерации."""
        if success:
            print("[RP Guard] Regeneration triggered")
            QTimer.singleShot(3500, self._end_recovery)
        else:
            print("[RP Guard] Regenerate failed — escalating")
            self._escalate_to_correction()

    def _escalate_to_correction(self) -> None:
        """Сбрасывает состояние guard'ов и отправляет OOC-коррекцию."""
        self._last_content_text = ""
        self._inject_correction_prompt()
        QTimer.singleShot(2500, self._end_recovery)

    def _end_recovery(self) -> None:
        """Завершает цикл восстановления и запускает таймер сброса счётчика."""
        self._loop_handling_in_progress = False
        # Через 15 секунд тишины счётчик попыток сбрасывается.
        QTimer.singleShot(15000, self._reset_recovery_counter)

    def _reset_recovery_counter(self) -> None:
        """Сбрасывает счётчик попыток восстановления, если нет активного процесса."""
        if not self._loop_handling_in_progress:
            self._recovery_attempts = 0

    # ------------------------------ correction prompt

    _CORRECTION_PROMPT = (
        "[OOC: Генерация была прервана из-за зацикливания. "
        "Продолжи сцену с того же места, но:\n"
        "— Не повторяй предыдущие абзацы и фразы.\n"
        "— Пиши полными, разнообразными предложениями.\n"
        "— Сдвинь сюжет вперёд: новое действие, реплика или решение.\n"
        "— Сохраняй голос персонажа и конфликтную динамику.\n"
        "Без OOC-комментариев. Сразу продолжай RP.]"
    )

    def _inject_correction_prompt(self) -> None:
        """Отправляет коррекционный OOC-промпт в чат."""
        print("[RP Guard] Injecting correction prompt")
        self._text_sender.send(
            self._CORRECTION_PROMPT, callback=self._on_correction_sent
        )

    def _on_correction_sent(self, success: bool) -> None:
        """Логирует результат отправки коррекционного промпта."""
        if success:
            print("[RP Guard] Correction prompt sent")
        else:
            print("[RP Guard] Correction prompt failed to send")

    def _auto_regenerate(self) -> None:
        """Запускает перегенерацию ответа (вспомогательный метод)."""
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

    def nudge_conflict(self) -> None:
        """Инъекция OOC-директивы для сохранения конфликта в сцене.

        В веб-режиме мы не можем редактировать system prompt, поэтому
        единственный способ «напомнить» модели о конфликтной динамике —
        отправить сообщение от лица пользователя с префиксом [OOC:...].
        DeepSeek V4 обычно воспринимает такие сообщения как мета-команду.
        """
        text = (
            "[OOC: Напоминание для сюжета — сохраняй конфликт и напряжение "
            "между персонажами. Не сглаживай противоречия, не мири их без "
            "явных действий пользователя. Персонаж действует в соответствии "
            "со своей карточкой, включая негативные и неудобные черты. "
            "Продолжай историю.]"
        )
        self._text_sender.send(text)

    def set_auto_nudge_interval(self, messages: int) -> None:
        """Авто-nudge каждые N сообщений. 0 — выключено."""
        self._auto_nudge_interval = max(0, messages)
        self._messages_since_nudge = 0

    def _maybe_auto_nudge(self) -> None:
        """Проверяет, не пора ли вставить авто-напоминание о конфликте."""
        if self._auto_nudge_interval <= 0:
            return
        self._messages_since_nudge += 1
        if self._messages_since_nudge >= self._auto_nudge_interval:
            self._messages_since_nudge = 0
            self.nudge_conflict()

    def get_last_response(self, callback) -> None:
        """Возвращает в callback(text: str) последний ответ DeepSeek."""
        if self._last_content_text.strip():
            callback(self._last_content_text.strip())
            return

        js = """
        (function() {
            const blocks = document.querySelectorAll('.ds-markdown');
            if (!blocks.length) return '';
            return blocks[blocks.length - 1].innerText || '';
        })();
        """
        self.web_view.page().runJavaScript(js, lambda res: callback((res or "").strip()))
