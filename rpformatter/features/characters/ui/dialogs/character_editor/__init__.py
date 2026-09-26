"""Публичный API редактора персонажа.

Снаружи фичи импортируют отсюда — не из конкретных модулей. Если
внутренняя раскладка изменится, внешние импорты останутся прежними.
"""

from .dialog import CharacterEditorDialog
from .item_editor_dialog import ItemEditorDialog

__all__ = ["CharacterEditorDialog", "ItemEditorDialog"]
