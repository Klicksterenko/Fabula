"""Определение путей к ресурсам фичи DeepSeek.

Ресурсы фичи лежат вне Python-пакета — в ``public/`` корня проекта:
JS-скрипты для инъекции и PNG-шаблон иконки регенерации. Эти файлы
нужно найти и при запуске из исходников, и в упакованном PyInstaller
приложении, где рабочий каталог другой.

Модуль — часть домена: без Qt, только :class:`pathlib.Path`.
"""

from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative_path: str) -> Path:
    """Возвращает абсолютный путь к ресурсу проекта.

    В упакованном виде (``sys.frozen``) корень ресурсов — временная
    папка PyInstaller ``sys._MEIPASS``. При запуске из исходников —
    текущий рабочий каталог (обычно корень репозитория).

    Args:
        relative_path: Путь относительно корня ресурсов, например
            ``"public/js/send_text.js"``.

    Returns:
        Абсолютный путь. Файл может не существовать — функция не
        проверяет наличие, только склеивает путь.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = Path.cwd()
    return base / relative_path


def public_root() -> Path:
    """Путь к папке ``public/`` в корне ресурсов проекта."""
    return resource_path("public")


def js_dir() -> Path:
    """Путь к папке с JS-скриптами, инъецируемыми в WebView.

    Содержит файлы вроде ``meta_parser.js``, ``send_text.js`` — они
    читаются :class:`~rpformatter.features.deepseek.services.js_loader.JsLoader`
    и выполняются на загруженной странице DeepSeek.
    """
    return public_root() / "js"


def regenerate_template_path() -> Path:
    """Путь к PNG-шаблону иконки «регенерировать ответ».

    Файл используется
    :class:`~rpformatter.features.deepseek.services.regenerate_clicker.RegenerateClicker`
    для поиска иконки на скриншоте страницы через OpenCV.
    """
    return public_root() / "opencv" / "void-reset.png"
