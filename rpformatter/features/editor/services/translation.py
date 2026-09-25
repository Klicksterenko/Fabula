from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QObject, Signal

_MAX_CHUNK = 4500


def translate_text(
        text: str,
        source_lang: str = "auto",
        target_lang: str = "en",
        *,
        timeout: float = 20.0,
) -> str:
    """
    Переводит текст. source_lang/target_lang — коды ISO (auto, ru, en, …).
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
    """Выполняет перевод в отдельном потоке."""

    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, text: str, source_lang: str, target_lang: str) -> None:
        super().__init__()
        self._text = text
        self._source_lang = source_lang
        self._target_lang = target_lang

    def run(self) -> None:
        try:
            result = translate_text(
                self._text,
                source_lang=self._source_lang,
                target_lang=self._target_lang,
            )
            self.finished.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
