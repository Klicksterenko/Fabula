import re
from typing import Any


class StringQuery:
    """Цепочка строковых операций. Завершается вызовом .from_(source)."""

    def __init__(self, operations=None):
        self._ops = operations or []  # список кортежей (func, args, kwargs)

    def _add_op(self, func, *args, **kwargs):
        return StringQuery(self._ops + [(func, args, kwargs)])

    def split(self, sep=None, maxsplit=-1):
        """str.split"""
        return self._add_op(lambda s: s.split(sep, maxsplit))

    def splitlines(self):
        """str.splitlines"""
        return self._add_op(lambda s: s.splitlines())

    def join(self, separator, iterable=None):
        def join_op(prev):
            return separator.join(iterable if iterable is not None else prev)

        return self._add_op(join_op)

    def index(self, idx):
        """Получить элемент по индексу (работает после split или других операций, возвращающих список)"""
        return self._add_op(lambda lst: lst[idx] if isinstance(lst, list) and -len(lst) <= idx < len(lst) else None)

    def slice(self, start=None, stop=None, step=None):
        """Срез строки или списка"""
        return self._add_op(lambda x: x[slice(start, stop, step)])

    def strip(self, chars=None):
        return self._add_op(lambda s: s.strip(chars) if hasattr(s, 'strip') else s)

    def lstrip(self, chars=None):
        return self._add_op(lambda s: s.lstrip(chars) if hasattr(s, 'lstrip') else s)

    def rstrip(self, chars=None):
        return self._add_op(lambda s: s.rstrip(chars) if hasattr(s, 'rstrip') else s)

    def lower(self):
        return self._add_op(lambda s: s.lower() if hasattr(s, 'lower') else s)

    def upper(self):
        return self._add_op(lambda s: s.upper() if hasattr(s, 'upper') else s)

    def capitalize(self):
        return self._add_op(lambda s: s.capitalize() if hasattr(s, 'capitalize') else s)

    def title(self):
        return self._add_op(lambda s: s.title() if hasattr(s, 'title') else s)

    def replace(self, old, new, count=-1):
        return self._add_op(lambda s: s.replace(old, new, count) if hasattr(s, 'replace') else s)

    def match(self, pattern, flags=0):
        """re.search, возвращает Match объект, который можно продолжить методами group, groups"""
        regex = re.compile(pattern, flags)

        def match_op(s):
            m = regex.search(s)
            if m is None:
                return None
            return _MatchResult(m)

        return self._add_op(match_op)

    def findall(self, pattern, flags=0):
        """re.findall – возвращает список найденных групп"""
        regex = re.compile(pattern, flags)
        return self._add_op(lambda s: regex.findall(s))

    def reversed(self):
        """Реверс строки или списка"""
        return self._add_op(lambda x: x[::-1] if hasattr(x, '__getitem__') else x)

    def then(self, next_query):
        """Переход к другому запросу (easyaccess или произвольная функция)"""

        def combine(prev_result):
            if callable(next_query):
                return next_query(prev_result)
            elif hasattr(next_query, 'from_'):
                return next_query.from_(prev_result)
            else:
                raise TypeError("next_query должен быть callable или иметь метод .from_")

        return self._add_op(combine)

    def map(self, func):
        """Применяет функцию к каждому элементу, если текущее значение – итерируемое."""
        return self._add_op(lambda seq: [func(x) for x in seq] if hasattr(seq, '__iter__') else func(seq))

    def each(self, func):
        """Алиас для функции map"""
        return self.map(func)

    def prepend(self, prefix):
        """Добавляет префикс к каждой строке (работает после splitlines)."""
        return self.map(lambda line: f"{prefix}{line}")

    def from_(self, source: Any, default: Any = None) -> Any:
        """Применяет все накопленные операции к source и возвращает результат."""
        result = source
        for func, args, kwargs in self._ops:
            try:
                result = func(result, *args, **kwargs) if args or kwargs else func(result)
            except (TypeError, ValueError):
                if default is not None:
                    return default
                raise
        return result


class _MatchResult:
    """Обёртка для re.Match, позволяющая вызывать .group(n), .groups(), .start() и т.д. в цепочке."""

    def __init__(self, match):
        self._match = match

    def group(self, n=0):
        return self._match.group(n)

    def groups(self, default=None):
        return self._match.groups(default)

    def start(self, group=0):
        return self._match.start(group)

    def end(self, group=0):
        return self._match.end(group)

    def then(self):
        """Позволяет продолжить после группы"""
        return self._match.group(0)