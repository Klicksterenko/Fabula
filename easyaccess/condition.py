from typing import Any, Callable, Union


class _ConditionQuery:
    def __init__(self, conditions=None, else_branch=None):
        self._conditions = conditions or []
        self._else_branch = else_branch

    def if_(self, predicate: Union[Callable[[Any], bool], Any]) -> "_ConditionQuery":
        """Начинает условный блок. predicate может быть функцией или значением (сравнение на равенство)."""
        # Для упрощения: если передан не callable, считаем равенством value == predicate
        if not callable(predicate):
            pred = lambda val: val == predicate
        else:
            pred = predicate
        return self.__class__(self._conditions + [(pred, None)], self._else_branch)

    def then(self, chain) -> "_ConditionQuery":
        """Задаёт цепочку (QueryChain, StringQuery, ValueQuery, KeyQuery или callable) для текущего if."""
        if not self._conditions:
            raise ValueError("Требуется вызов .if_() перед .then()")
        # заменим последний элемент (predicate, None) на (predicate, chain)
        conditions = self._conditions[:-1] + [(self._conditions[-1][0], chain)]
        return self.__class__(conditions, self._else_branch)

    def elif_(self, predicate) -> "_ConditionQuery":
        """Добавляет новую ветку elif."""
        if not callable(predicate):
            pred = lambda val: val == predicate
        else:
            pred = predicate
        return self.__class__(self._conditions + [(pred, None)], self._else_branch)

    def else_(self, chain) -> "_ConditionQuery":
        """Добавляет ветку else."""
        return self.__class__(self._conditions, chain)

    def from_(self, source: Any, default: Any = None) -> Any:
        """Вычисляет: проверяет условия по порядку, применяет соответствующую цепочку.
           Если ни одно не подошло и есть else – применяет else, иначе возвращает default."""
        for predicate, then_chain in self._conditions:
            if predicate(source):
                if then_chain is None:
                    return source
                return self._apply_chain(then_chain, source)
        if self._else_branch is not None:
            return self._apply_chain(self._else_branch, source)
        return default

    def _apply_chain(self, chain, source):
        """Применяет цепочку (может быть QueryChain, StringQuery, ValueQuery, KeyQuery или callable/wrapped)."""
        if hasattr(chain, 'from_'):
            return chain.from_(source)
        elif callable(chain):
            return chain(source)
        else:
            return chain
