"""Встроенный чат DeepSeek.

Публичный API фичи — один класс:
:class:`~rpformatter.features.deepseek.ui.webview.DeepSeekWebContainer`.
Внутреннее устройство (профиль, JS-мост, сервисы отправки) скрыто за
ним: главное окно работает только с контейнером и не должно знать
о деталях WebEngine.
"""

from .ui.webview import DeepSeekWebContainer

__all__ = ["DeepSeekWebContainer"]