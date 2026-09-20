from typing import Any

from .utils import normalize_path, safe_get
from .exceptions import PathNotFoundError


class SetValueQuery:
    def __init__(self, path):
        self._path = path

    def to(self, source: dict, value: Any, create_missing: bool = True) -> Any:
        """Устанавливает значение по пути. При create_missing=True создаёт промежуточные словари."""
        parts = normalize_path(self._path)
        current = source
        for i, part in enumerate(parts[:-1]):
            if isinstance(current, dict):
                if part not in current:
                    if create_missing:
                        current[part] = {}
                    else:
                        raise PathNotFoundError(f"Missing segment {part}")
                current = current[part]
            elif isinstance(current, list) and isinstance(part, int):
                if part >= len(current):
                    if create_missing:
                        current.extend([None] * (part - len(current) + 1))
                    else:
                        raise IndexError(part)
                current = current[part]
            else:
                raise TypeError(f"Cannot navigate through {type(current)}")
        last = parts[-1]
        if isinstance(current, dict):
            current[last] = value
        elif isinstance(current, list) and isinstance(last, int):
            if last >= len(current):
                current.extend([None] * (last - len(current) + 1))
            current[last] = value
        elif hasattr(current, last):
            setattr(current, last, value)
        else:
            raise TypeError(f"Cannot set value on {type(current)}")
        return source


def set_value(path):
    return SetValueQuery(path)


def delete(path):
    class _DeleteQuery:
        def from_(self, source):
            parts = normalize_path(path)
            current = source
            for part in parts[:-1]:
                current = safe_get(current, part)
                if current is None:
                    raise PathNotFoundError(path)
            last = parts[-1]
            if isinstance(current, dict):
                del current[last]
            elif isinstance(current, list) and isinstance(last, int):
                del current[last]
            elif hasattr(current, last):
                delattr(current, last)
            else:
                raise PathNotFoundError(path)
            return source

    return _DeleteQuery()
