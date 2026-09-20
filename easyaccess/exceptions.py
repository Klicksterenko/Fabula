class EasyAccessError(Exception):
    """Базовое исключение библиотеки."""


class PathNotFoundError(EasyAccessError, KeyError, IndexError):
    """Путь не найден."""


class InvalidPathError(EasyAccessError):
    """Некорректный формат пути."""
