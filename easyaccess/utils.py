from typing import Any, Union, List

Path = Union[str, List[Union[str, int]]]


def normalize_path(path: Path) -> list[int | str] | list[Any] | list[list[int | str]]:
    """Преобразует путь в список частей: 'a.b.0' → ['a','b',0]."""
    if isinstance(path, str):
        parts = []
        for part in path.split('.'):
            if part.isdigit():
                parts.append(int(part))
            else:
                parts.append(part)
        return parts
    elif isinstance(path, (list, tuple)):
        return list(path)
    else:
        return [path]


def is_indexable(obj: Any) -> bool:
    """Проверяет, поддерживает ли объект индексацию (list, tuple, dict)."""
    return isinstance(obj, (list, tuple, dict))


def safe_get(obj: Any, key: Union[str, int], default=None) -> Any:
    """Безопасное получение элемента из dict, list, или объекта."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    elif isinstance(obj, (list, tuple)) and isinstance(key, int):
        if 0 <= key < len(obj):
            return obj[key]
        return default
    elif hasattr(obj, key):
        return getattr(obj, key)
    return default
