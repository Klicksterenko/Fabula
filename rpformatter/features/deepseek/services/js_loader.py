"""Загрузка JS-скриптов для инъекции в WebView.

Скрипты лежат в ``public/js`` и читаются с диска при каждой загрузке
страницы. Все они инъецируются в контекст страницы DeepSeek через
:meth:`~PySide6.QtWebEngineWidgets.QWebEngineView.page` и расширяют
поведение сайта: парсят мета-блок, отправляют сообщения, ищут
элементы управления.
"""

from __future__ import annotations

from pathlib import Path


class JsLoader:
    """Читает JS-файлы из заданной директории.

    Класс не кэширует содержимое: файлы перечитываются при каждом
    вызове. Это сознательный выбор — скрипты небольшие, а их правка
    во время отладки должна сразу отражаться в поведении WebView
    без перезапуска приложения.
    """

    def __init__(self, directory: Path) -> None:
        """Создаёт загрузчик с фиксированной директорией.

        Args:
            directory: Папка с JS-файлами. Обычно
                :func:`~rpformatter.features.deepseek.domain.resources.js_dir`.
        """
        self._dir = directory

    def load(self, filename: str) -> str:
        """Читает один файл и возвращает его содержимое.

        Если файла нет — возвращает пустую строку и печатает диагностику
        в stdout. Исключение не поднимается: отсутствие скрипта не
        должно ронять приложение, WebView просто получит меньше
        функциональности.

        Args:
            filename: Имя файла внутри директории, без пути.

        Returns:
            Содержимое файла или пустая строка.
        """
        path = self._dir / filename
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            print(f"[DeepSeek] JS file not found: {path}")
            return ""

    def load_all(self, black_list: list[str] | None) -> list[str]:
        """Читает все файлы из директории в алфавитном порядке.

        Порядок инъекции важен: скрипты могут зависеть друг от друга
        (например, установка моста должна произойти до парсера).
        Алфавитный порядок — простое соглашение: если появится скрипт,
        который должен идти строго первым, ему достаточно дать имя с
        ранним алфавитным префиксом.

        Пустые файлы и не-файлы (подпапки) пропускаются. Если директории
        нет — возвращается пустой список.

        Returns:
            Список содержимого файлов, готовый к последовательной
            инъекции через ``runJavaScript``.
        """
        if not self._dir.is_dir():
            return []

        content_list = []
        for path in sorted(self._dir.iterdir()):
            if path.is_file() and path.name not in black_list:
                content_list.append(self.load(path.name))

        return content_list
