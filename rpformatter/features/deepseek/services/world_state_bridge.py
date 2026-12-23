"""Мост JS → Python для приёма мета-блока DeepSeek.

Класс :class:`WorldStateBridge` регистрируется в
:class:`~PySide6.QtWebChannel.QWebChannel` под именем ``pythonBridge``,
и с этого момента JS на странице DeepSeek может вызвать его метод
``postMessage``. Именно так на сторону Python попадает мета-блок —
строка вроде ``"Гров, Дорсет — 13:20, 02.06.1980"`` — из
:file:`meta_parser.js`.

Схема передачи:

1. JS вызывает ``pythonBridge.postMessage(JSON.stringify({...}))``.
2. :class:`WorldStateBridge` парсит JSON и проверяет тип сообщения.
3. Если тип ``worldStateUpdate``, эмитится :attr:`WorldStateBridge.worldStateReceived`
   с содержимым поля ``content``.
4. Главное окно подписано на сигнал и обновляет дату мира в
   :class:`~rpformatter.core.stores.characters_store.CharactersStore`.

Мост — тонкий фильтр: он не интерпретирует мета-блок, только
проверяет формат конверта и передаёт содержимое дальше.
"""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Signal, Slot


class WorldStateBridge(QObject):
    """Мост JS → Python для приёма обновлений мета-блока.

    JS вызывает ``pythonBridge.postMessage(jsonString)`` со строкой
    вида::

        {"type": "worldStateUpdate", "content": "<meta content>"}

    Все поля обязательны: сообщения без ``type == "worldStateUpdate"``
    или без ``content`` игнорируются. Такая фильтрация нужна, потому
    что мост — единственная точка приёма, и через него может случайно
    уйти что-то ещё.
    """

    worldStateReceived = Signal(str)
    """Эмитится с содержимым мета-блока.

    Аргумент — строка, которую вернул JS в поле ``content``. Если
    поля не было, эмитится пустая строка — вызывающий код должен
    сам отбросить пустое значение.
    """

    textStreamReceived = Signal(str)
    """Эмитится с новым текстом из чата для анализа на зацикливание."""

    reasoningStreamReceived = Signal(str)
    """Эмитится с текстом reasoning-блока (thinking) для анализа."""

    chatHistoryReceived = Signal(dict)
    """Эмитится при загрузке полной ветки сообщений чата DeepSeek."""

    @Slot(str)
    def postMessage(self, payload_json: str) -> None:
        """Принимает сообщение от JS и эмитит сигнал, если формат верный.

        Метод помечен :class:`~PySide6.QtCore.Slot` — это обязательно,
        иначе :class:`~PySide6.QtWebChannel.QWebChannel` не сможет
        вызывать его из JS.

        Ошибки парсинга и неправильный формат не поднимают исключений:
        невалидное сообщение просто молча игнорируется. Это защищает
        от падения приложения из-за случайного мусора в канале.

        Args:
            payload_json: JSON-строка от JS. Не-dict (число, массив,
                строка) игнорируется.
        """
        try:
            data = json.loads(payload_json)
        except (TypeError, ValueError):
            return

        if not isinstance(data, dict):
            return

        if data.get("type") == "worldStateUpdate":
            self.worldStateReceived.emit(data.get("content", ""))

        elif data.get("type") == "textStreamUpdate":
            self.textStreamReceived.emit(data.get("content", ""))

        elif data.get("type") == "reasoningStreamUpdate":
            self.reasoningStreamReceived.emit(data.get("content", ""))

        elif data.get("type") == "chatHistoryUpdate":
            content = data.get("content")
            if isinstance(content, dict):
                self.chatHistoryReceived.emit(content)
