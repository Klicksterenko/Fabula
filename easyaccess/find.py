from typing import Any, Optional


class KeyQuery:
    def __init__(self, value_or_predicate):
        self._value = value_or_predicate

    def from_(self, source: Any) -> Optional[Any]:
        predicate = self._value if callable(self._value) else lambda v: v == self._value
        if isinstance(source, dict):
            for k, v in source.items():
                if predicate(v):
                    return k
        elif isinstance(source, (list, tuple)):
            for idx, v in enumerate(source):
                if predicate(v):
                    return idx
        elif hasattr(source, '__dict__'):
            for k, v in source.__dict__.items():
                if predicate(v):
                    return k
        return None


def get_key(value_or_predicate):
    return KeyQuery(value_or_predicate)
