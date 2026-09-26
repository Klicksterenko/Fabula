"""Перевод текста через публичный API Google Translate.

Модуль — сервисный слой фичи editor. Содержит две независимые части:

- **Сетевой слой** — :func:`~rpformatter.features.editor.services.translation.translate_text`
  и вспомогательные функции разбиения на куски. Работает с HTTP
  напрямую через :mod:`urllib`, без внешних SDK.

- **Обёртка для Qt** — :class:`~rpformatter.features.editor.services.translation.TranslateWorker`,
  которая переносит сетевой вызов в отдельный поток и эмитит
  результат через сигналы. Используется
  :class:`~rpformatter.features.editor.ui.popups.translator_popup.TranslatorPopup`.

API — публичный эндпоинт Google Translate, который используется
браузерным клиентом. Ключ не нужен, но и гарантий стабильности нет:
если Google изменит формат ответа, придётся править
:func:`~rpformatter.features.editor.services.translation._translate_chunk`.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QObject, Signal

_MAX_CHUNK = 4500
"""Максимальный размер одного запроса в символах.

Google Translate через браузерный эндпоинт принимает довольно длинные
строки, но при превышении лимита возвращает 413 или обрезает ответ.
4500 — безопасное значение с запасом: работает и для URL-кодированных
кириллических текстов, и для многобайтных символов вроде японского.
"""


def translate_text(
        text: str,
        source_lang: str = "auto",
        target_lang: str = "en",
        *,
        timeout: float = 20.0,
) -> str:
    """Переводит текст, разбивая его на куски при необходимости.

    Каждый кусок переводится отдельным HTTP-запросом, потом ответы
    склеиваются. Разбиение идёт по абзацам: сначала текст режется по
    символу ``\\n``, а потом абзацы группируются в куски, не превышающие
    :data:`_MAX_CHUNK`. Абзац длиннее лимита режется принудительно
    по символам — это редкий случай, но без него одна длинная строка
    без переводов ломала бы весь перевод.

    Args:
        text: Текст для перевода. Пробелы в начале и конце обрезаются.
        source_lang: ISO-код языка источника. ``"auto"`` — определить
            автоматически.
        target_lang: ISO-код целевого языка.
        timeout: Таймаут одного HTTP-запроса в секундах.

    Returns:
        Переведённый текст. Пустые куски игнорируются, между кусками
        не добавляется никаких пробелов — разделители уже содержатся
        в исходном тексте.

    Raises:
        ValueError: Если текст пустой или состоит только из пробелов.
        ConnectionError: Если не удалось подключиться к сервису.
        RuntimeError: Если ответ сервиса некорректен или пуст.
    """
    stripped = (text or "").strip()
    if not stripped:
        raise ValueError("Введите текст для перевода")

    chunks = _split_chunks(stripped)
    translated_parts: list[str] = []
    for chunk in chunks:
        translated_parts.append(
            _translate_chunk(chunk, source_lang, target_lang, timeout=timeout)
        )
    return "".join(translated_parts)


def _split_chunks(text: str) -> list[str]:
    """Разбивает текст на куски, не превышающие :data:`_MAX_CHUNK`.

    Стратегия — жадная группировка абзацев. Проходим по строкам, копим
    их в текущий кусок, пока он помещается в лимит. Как только
    следующая строка не влезает — закрываем текущий кусок и начинаем
    новый.

    Строка длиннее лимита режется принудительно на равные части с
    добавлением ``\\n`` в конец: без добавления разделителя куски
    склеились бы в одно слово. Это редкий случай, потому что обычно
    абзацы в RP-тексте короче.

    Args:
        text: Исходный текст.

    Returns:
        Список кусков, готовых к отправке по одному. Если текст
        помещается целиком — список из одного элемента.
    """
    if len(text) <= _MAX_CHUNK:
        return [text]

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for paragraph in text.split("\n"):
        part = paragraph + "\n"
        if len(part) > _MAX_CHUNK:
            if current:
                chunks.append("".join(current))
                current = []
                current_len = 0
            for i in range(0, len(paragraph), _MAX_CHUNK):
                chunks.append(paragraph[i: i + _MAX_CHUNK] + "\n")
            continue
        if current_len + len(part) > _MAX_CHUNK and current:
            chunks.append("".join(current))
            current = []
            current_len = 0
        current.append(part)
        current_len += len(part)
    if current:
        chunks.append("".join(current))
    return chunks or [text]


def _translate_chunk(
        text: str,
        source_lang: str,
        target_lang: str,
        *,
        timeout: float,
) -> str:
    """Переводит один кусок текста одним HTTP-запросом.

    Формат запроса — стандартный для публичного эндпоинта Google
    Translate. Ответ приходит в виде вложенного JSON-массива, где
    ``payload[0]`` — список сегментов перевода. Каждый сегмент —
    массив, где первый элемент — переведённый кусок, второй —
    исходный.

    Перевод собирается из первых элементов всех сегментов: Google
    может дробить длинный ввод на несколько сегментов, даже если
    он помещается в лимит по символам (например, по предложениям).

    Args:
        text: Текст куска.
        source_lang: ISO-код языка источника или ``"auto"``.
        target_lang: ISO-код целевого языка.
        timeout: Таймаут HTTP-запроса в секундах.

    Returns:
        Переведённый текст.

    Raises:
        ConnectionError: Ошибка сети, таймаут, DNS.
        RuntimeError: Некорректный JSON или пустой ответ.
    """
    params = urllib.parse.urlencode(
        {
            "client": "gtx",
            "sl": source_lang or "auto",
            "tl": target_lang,
            "dt": "t",
            "q": text,
        }
    )
    url = f"https://translate.googleapis.com/translate_a/single?{params}"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "RPFormatter/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise ConnectionError(
            "Не удалось подключиться к сервису перевода. Проверьте интернет."
        ) from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("Некорректный ответ сервиса перевода") from exc

    if not payload or not payload[0]:
        raise RuntimeError("Пустой ответ перевода")

    parts: list[str] = []
    for item in payload[0]:
        if item and item[0]:
            parts.append(str(item[0]))
    result = "".join(parts)
    if not result.strip():
        raise RuntimeError("Не удалось получить перевод")
    return result


class TranslateWorker(QObject):
    """Выполняет перевод в отдельном потоке.

    Сетевой вызов :func:`~rpformatter.features.editor.services.translation.translate_text`
    синхронный и блокирующий — при переводе длинного текста он
    занимает от нескольких сотен миллисекунд до секунд. Запускать
    его в главном потоке нельзя: интерфейс замёрзнет.

    Паттерн использования: worker создаётся в главном потоке,
    перемещается через ``moveToThread`` в рабочий, запускается по
    сигналу ``thread.started``. Результат приходит через
    :attr:`TranslateWorker.finished` или :attr:`TranslateWorker.failed`.

    Экземпляр одноразовый: после завершения перевода его нужно
    удалить, а для следующего перевода создать новый.
    """

    finished = Signal(str)
    """Эмитится с переведённым текстом при успехе."""

    failed = Signal(str)
    """Эмитится с сообщением об ошибке при сбое.

    Ошибки сети, таймауты и некорректные ответы сервиса
    превращаются в человекочитаемые сообщения — их можно
    показывать пользователю как есть.
    """

    def __init__(self, text: str, source_lang: str, target_lang: str) -> None:
        """Создаёт worker с фиксированным запросом.

        Параметры сохраняются, но не используются до вызова
        :meth:`run` — так worker можно безопасно перемещать между
        потоками до старта.

        Args:
            text: Текст для перевода.
            source_lang: ISO-код языка источника или ``"auto"``.
            target_lang: ISO-код целевого языка.
        """
        super().__init__()
        self._text = text
        self._source_lang = source_lang
        self._target_lang = target_lang

    def run(self) -> None:
        """Выполняет перевод. Вызывается в рабочем потоке.

        Все исключения перехватываются: любая ошибка превращается
        в :attr:`failed` с текстом ошибки. Иначе исключение всплыло
        бы в потоке и обрушило приложение без внятного сообщения.
        """
        try:
            result = translate_text(
                self._text,
                source_lang=self._source_lang,
                target_lang=self._target_lang,
            )
            self.finished.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
