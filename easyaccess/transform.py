from typing import Any, Callable
from .extract import get_value


class QueryChain:
    """Позволяет строить цепочки операций над данными."""

    def __init__(self, data: Any):
        self._data = data
        self._operations = []

    def get(self, path: str) -> 'QueryChain':
        """Извлекает значение по пути."""
        self._operations.append(('get', (path,), {}))
        return self

    def filter(self, predicate: Callable[[Any], bool]) -> 'QueryChain':
        """Фильтрует список/словарь."""
        self._operations.append(('filter', (predicate,), {}))
        return self

    def map(self, func: Callable[[Any], Any]) -> 'QueryChain':
        self._operations.append(('map', (func,), {}))
        return self

    def pluck(self, *paths: str) -> 'QueryChain':
        """Извлекает несколько полей из каждого элемента списка."""
        self._operations.append(('pluck', (paths,), {}))
        return self

    def where(self, **conditions) -> 'QueryChain':
        """Фильтрация по равенству полей."""
        self._operations.append(('where', (), conditions))
        return self

    def sort_by(self, key_path: str, reverse: bool = False) -> 'QueryChain':
        self._operations.append(('sort_by', (key_path, reverse), {}))
        return self

    def group_by(self, group_path: str) -> 'QueryChain':
        self._operations.append(('group_by', (group_path,), {}))
        return self

    def value(self) -> Any:
        """Выполняет цепочку операций и возвращает результат."""
        data = self._data
        for op_name, args, kwargs in self._operations:
            if op_name == 'get':
                path = args[0]
                data = get_value(path).from_(data)
            elif op_name == 'filter':
                data = [x for x in data if args[0](x)] if isinstance(data, list) else data
            elif op_name == 'map':
                data = [args[0](x) for x in data] if isinstance(data, list) else args[0](data)
            elif op_name == 'pluck':
                paths = args[0]
                data = [{p: get_value(p).from_(item) for p in paths} for item in data]
            elif op_name == 'where':
                data = [item for item in data if
                        all(get_value(k).from_(item) == v for k, v in kwargs.items())]
            elif op_name == 'sort_by':
                key_path, reverse = args
                data = sorted(data, key=lambda x: get_value(key_path).from_(x), reverse=reverse)
            elif op_name == 'group_by':
                group_path = args[0]
                groups = {}
                for item in data:
                    key = get_value(group_path).from_(item)
                    groups.setdefault(key, []).append(item)
                data = groups
        return data

    def list(self) -> list:
        """Алиас для value(), гарантирующий список."""
        res = self.value()
        return res if isinstance(res, list) else [res]

    def dict(self) -> dict:
        res = self.value()
        return res if isinstance(res, dict) else {}


def query(data: Any) -> QueryChain:
    return QueryChain(data)
