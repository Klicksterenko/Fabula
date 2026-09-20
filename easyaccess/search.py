import re
from typing import Any, Iterator, Tuple, Union


def search(data: Any, pattern: Union[str, re.Pattern], recursive: bool = True) -> Iterator[Tuple[str, Any]]:
    """Ищет все вхождения pattern в ключах и значениях (рекурсивно). Возвращает (путь, совпадение)."""
    regex = re.compile(pattern) if isinstance(pattern, str) else pattern

    def _search(obj, path=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                full_key = f"{path}.{k}" if path else k
                if regex.search(str(k)):
                    yield (full_key, k)
                yield from _search(v, full_key)
        elif isinstance(obj, (list, tuple)):
            for i, item in enumerate(obj):
                yield from _search(item, f"{path}.{i}" if path else str(i))
        else:
            if regex.search(str(obj)):
                yield (path, obj)

    if recursive:
        yield from _search(data)
    else:
        if isinstance(data, dict):
            for k, v in data.items():
                if regex.search(str(k)):
                    yield (k, k)
                if regex.search(str(v)):
                    yield (k, v)
        elif isinstance(data, (list, tuple)):
            for i, item in enumerate(data):
                if regex.search(str(item)):
                    yield (str(i), item)
