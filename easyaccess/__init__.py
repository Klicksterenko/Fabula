from .extract import get_value
from .find import get_key
from .transform import query
from .modify import set_value, delete
from .search import search
from .paths import get_paths
from .exceptions import EasyAccessError, PathNotFoundError, InvalidPathError
from .string_ops import StringQuery
from .condition import _ConditionQuery


# Дополнительные удобные алиасы
def collect(data):
    """Алиас для query(data), ориентированный на коллекции."""
    return query(data)


def s():
    """Начало цепочки строковых операций."""
    return StringQuery()


def str_ops():
    """Алиас для s()."""
    return StringQuery()


def v(path):
    """Краткая форма get_value(path)"""
    return get_value(path)


def k(value):
    """Краткая форма get_key(value)"""
    return get_key(value)


def if_(predicate):
    """Начинает условную конструкцию. Используйте с .then() и .else_()."""
    return _ConditionQuery().if_(predicate)


def case(predicate=None):
    """Алиас для if_ (как switch/case)."""
    return if_(predicate) if predicate is not None else _ConditionQuery().if_(lambda x: True)


__all__ = [
    'get_value', 'get_key', 'query', 'collect', 'set_value', 'delete',
    'search', 'get_paths', 'v', 'k',
    'EasyAccessError', 'PathNotFoundError', 'InvalidPathError'
]
