"""Persistent-профиль для встроенного WebView DeepSeek.

:class:`~PySide6.QtWebEngineCore.QWebEngineProfile` — это контейнер
для cookies, кэша и настроек WebEngine. По умолчанию он не сохраняет
данные между запусками, а нам нужно, чтобы пользователь авторизовался
в DeepSeek один раз и больше не видел форму входа.

Модуль создаёт профиль с именем ``rpformatter_deepseek`` и раскладывает
по диску три каталога:

- ``storage`` — localStorage, IndexedDB, service workers.
- ``cache`` — HTTP-кэш.

Куда именно — определяется через :class:`~PySide6.QtCore.QStandardPaths`,
поэтому путь корректный на любой ОС.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineSettings


def create_deepseek_profile(parent: QObject | None = None) -> QWebEngineProfile:
    """Создаёт persistent-профиль DeepSeek с cookies и кэшем на диске.

    Профиль привязан к каталогу ``<AppData>/RPFormatter/webengine/``,
    где хранит всё состояние. Имя профиля фиксировано — ``"rpformatter_deepseek"`` —
    это позволяет WebEngine различать профили, если приложение когда-нибудь
    заведёт второй.

    Дополнительно включается флаг ``JavascriptCanAccessClipboard``:
    без него JS на странице DeepSeek не сможет читать буфер обмена,
    а вставка текста с клавиатуры в WebView работала бы криво.

    Args:
        parent: Qt-родитель профиля. Передаётся как обычно в конструктор
            :class:`~PySide6.QtWebEngineCore.QWebEngineProfile`. Если
            ``None``, профиль живёт до конца приложения.

    Returns:
        Настроенный профиль с постоянным хранилищем.
    """
    base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    if not base:  # страховка от пустой строки
        base = str(Path.home() / ".rpformatter")

    root = Path(base) / "RPFormatter" / "webengine"
    storage = root / "storage"
    cache = root / "cache"
    storage.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)

    # Диагностика — пусть будет, пригодится
    print(f"[DeepSeek] persistent storage: {storage}")

    profile = QWebEngineProfile("rpformatter_deepseek", parent)
    profile.setPersistentStoragePath(str(storage))
    profile.setCachePath(str(cache))
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
    )

    settings = profile.settings()
    settings.setAttribute(QWebEngineSettings.JavascriptCanAccessClipboard, True)
    settings.setAttribute(QWebEngineSettings.ScrollAnimatorEnabled, False)
    settings.setAttribute(QWebEngineSettings.JavascriptCanAccessClipboard, True)
    return profile
