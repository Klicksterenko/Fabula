"""Публичный API виджета редактора.

Снаружи фичи и другие модули импортируют только
:class:`~rpformatter.features.editor.ui.widgets.smart_text_edit.editor.SmartTextEdit`.
Остальные модули пакета — служебные: подсветка, звук, оверлей шрифта,
контекстное меню. Их внутреннее устройство может меняться без влияния
на внешний код.
"""

from .editor import SmartTextEdit

__all__ = ["SmartTextEdit"]
