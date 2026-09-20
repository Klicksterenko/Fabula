"""Загрузка системных промптов сеттингов и ссылок на чат из JSON."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def json_path() -> Path:
    """
    Путь к settings_prompts.json:
    - рядом с exe (если есть) — чтобы можно было править без пересборки;
    - иначе в каталоге PyInstaller onefile (sys._MEIPASS);
    - при разработке — рядом с этим модулем.
    """
    name = "settings_prompts.json"
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        next_to_exe = exe_dir / name
        if next_to_exe.is_file():
            return next_to_exe
        base = getattr(sys, "_MEIPASS", None)
        if base:
            return Path(base) / name
        return exe_dir / name

    project_root = Path(__file__).resolve().parents[2]
    candidate = project_root / "public" / name
    if candidate.is_file():
        return candidate

    # Fallback: keep legacy behavior (next to this module).
    return Path(__file__).resolve().parent / name


def load_settings_config():
    """
    Возвращает:
    - prompts_by_title: заголовок сеттинга -> system_prompt
    - chat_urls_by_title: заголовок -> URL чата DeepSeek (или default)
    - default_chat_url: запасной URL из поля default_deepseek_chat_url
    - warning_prompts_by_title: заголовок сеттинга -> warning_prompt
    """
    path = json_path()
    default_chat = "https://chat.deepseek.com/"
    if not path.exists():
        return {}, {}, default_chat

    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        return {}, {}, default_chat

    default_chat = str(data.get("default_deepseek_chat_url", default_chat)).strip() or default_chat

    prompts_by_title: dict[str, str] = {}
    chat_urls_by_title: dict[str, str] = {}
    warning_prompts_by_title: dict[str, str] = {}

    for item in data.get("settings", []):
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        if not title or not isinstance(title, str):
            continue
        title = title.strip()
        if not title:
            continue

        prompt = item.get("system_prompt", "")
        prompts_by_title[title] = prompt if isinstance(prompt, str) else ""

        url = item.get("deepseek_chat_url", "")
        url = url.strip() if isinstance(url, str) else ""
        chat_urls_by_title[title] = url or default_chat

        warning_prompt = item.get("warning_prompt", "")
        warning_prompts_by_title[title] = warning_prompt if isinstance(warning_prompt, str) else ""

    return prompts_by_title, chat_urls_by_title, default_chat, warning_prompts_by_title


PROMPTS_BY_TITLE, CHAT_URLS_BY_TITLE, DEFAULT_DEEPSEEK_CHAT_URL, WARNING_PROMPTS_BY_TITLE = load_settings_config()
