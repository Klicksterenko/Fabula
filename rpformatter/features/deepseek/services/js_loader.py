from __future__ import annotations

from pathlib import Path


class JsLoader:
    """Читает JS-файлы из заданной директории (обычно ``public/js``)."""

    def __init__(self, directory: Path) -> None:
        self._dir = directory

    def load(self, filename: str) -> str:
        path = self._dir / filename
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            print(f"[DeepSeek] JS file not found: {path}")
            return ""

    def load_all(self) -> list[str]:
        if not self._dir.is_dir():
            return []
        return [
            content
            for path in sorted(self._dir.iterdir())
            if path.is_file() and (content := self.load(path.name))
        ]