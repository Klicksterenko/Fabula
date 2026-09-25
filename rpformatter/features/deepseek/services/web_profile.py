from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineSettings


def create_deepseek_profile(parent: QObject | None = None) -> QWebEngineProfile:
    """Persistent-профиль DeepSeek с cookies и кэшем на диске."""
    root = (
        Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
        / "RPFormatter"
        / "webengine"
    )
    root.mkdir(parents=True, exist_ok=True)

    profile = QWebEngineProfile("rpformatter_deepseek", parent)
    profile.setPersistentStoragePath(str(root / "storage"))
    profile.setCachePath(str(root / "cache"))
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
    )

    settings = profile.settings()
    settings.setAttribute(QWebEngineSettings.JavascriptCanAccessClipboard, True)
    return profile