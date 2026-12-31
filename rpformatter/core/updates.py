"""Проверка и загрузка обновлений из GitHub Releases. Без зависимости от Qt."""

from __future__ import annotations

import hashlib
import json
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

_API = "https://api.github.com/repos/Klicksterenko/Fabula/releases/latest"
_LIST_API = _API.removesuffix("/latest") + "?per_page=100"
_HEADERS = {"User-Agent": "Fabula-Updater", "Accept": "application/vnd.github+json"}
ASSET_NAME = "FabulaSetup.exe"


@dataclass(frozen=True, slots=True)
class Release:
    version: str
    url: str
    sha256: str


@dataclass(frozen=True, slots=True)
class ReleaseNotes:
    version: str
    date: str
    body: str


def fetch_notes(after: str, up_to: str) -> list[ReleaseNotes]:
    """Заметки релизов ``after < версия <= up_to``, новые сверху."""
    request = urllib.request.Request(_LIST_API, headers=_HEADERS)
    with urllib.request.urlopen(request, timeout=10) as response:
        data = json.load(response)

    found = []
    for item in data:
        if item.get("draft") or item.get("prerelease"):
            continue
        try:
            key = _parse(str(item.get("tag_name", "")))
        except ValueError:
            continue
        if _parse(after) < key <= _parse(up_to):
            date = str(item.get("published_at", ""))[:10]
            note = ReleaseNotes(
                ".".join(map(str, key)),
                ".".join(reversed(date.split("-"))),
                str(item.get("body") or "").replace("\r\n", "\n").strip(),
            )
            found.append((key, note))
    return [note for _, note in sorted(found, key=lambda p: p[0], reverse=True)]


def _parse(version: str) -> tuple[int, ...]:
    """``v1.2.0`` -> ``(1, 2, 0)``. Теги вида ``1.2.0-beta`` отклоняются."""
    return tuple(int(part) for part in version.strip().lstrip("vV").split("."))


def find_update(current: str) -> Release | None:
    """Возвращает релиз новее ``current`` или ``None``.

    Raises:
        OSError: нет сети или GitHub недоступен.
        ValueError: непонятный тег или ответ.
    """
    request = urllib.request.Request(_API, headers=_HEADERS)
    with urllib.request.urlopen(request, timeout=10) as response:
        data = json.load(response)

    tag = str(data.get("tag_name", ""))
    if _parse(tag) <= _parse(current):
        return None
    for asset in data.get("assets", []):
        digest = str(asset.get("digest") or "")
        if asset.get("name") == ASSET_NAME and digest.startswith("sha256:"):
            return Release(tag.lstrip("vV"), asset["browser_download_url"], digest[7:])
    return None


def download(release: Release) -> Path:
    """Скачивает установщик во временную папку и сверяет SHA-256."""
    target = Path(tempfile.mkdtemp(prefix="fabula-update-")) / ASSET_NAME
    digest = hashlib.sha256()
    request = urllib.request.Request(release.url, headers=_HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response, target.open("wb") as out:
        while chunk := response.read(1 << 20):
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != release.sha256:
        target.unlink(missing_ok=True)
        raise ValueError("Контрольная сумма установщика не совпала")
    return target
