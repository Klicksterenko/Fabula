from .utils import normalize_path, safe_get
from .exceptions import PathNotFoundError
from typing import Any


class ValueQuery:
    def __init__(self, path):
        self._path = path

    def from_(self, source: Any, default: Any = None) -> Any:
        parts = normalize_path(self._path)
        current = source
        for part in parts:
            current = safe_get(current, part)
            if current is None:
                if default is not None:
                    return default
                raise PathNotFoundError(f"Path {self._path} not found")
        return current

    def __repr__(self):
        return f"<ValueQuery path={self._path!r}>"


def get_value(path):
    return ValueQuery(path)
