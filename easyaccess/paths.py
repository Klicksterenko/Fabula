from typing import Any, Iterator


def get_paths(data: Any, current_path: str = "") -> Iterator[str]:
    """Генерирует все пути в структуре данных в формате 'a.b.0.c'."""
    if isinstance(data, dict):
        for k, v in data.items():
            new_path = f"{current_path}.{k}" if current_path else k
            yield new_path
            yield from get_paths(v, new_path)
    elif isinstance(data, (list, tuple)):
        for i, item in enumerate(data):
            new_path = f"{current_path}.{i}" if current_path else str(i)
            yield new_path
            yield from get_paths(item, new_path)
