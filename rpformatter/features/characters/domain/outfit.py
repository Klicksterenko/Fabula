"""Домен наряда: категории, сортировка и текстовое описание.

Модуль — часть домена фичи characters: чистые функции без зависимости
от Qt. Используется тремя UI-компонентами:

- :class:`~rpformatter.features.characters.ui.dialogs.character_editor.panels.outfit_panel.OutfitPanel`
  — сортирует список наряда для отображения.
- :class:`~rpformatter.features.characters.ui.dialogs.character_editor.panels.presets_panel.PresetsPanel`
  — сортирует превью пресета.
- :class:`~rpformatter.features.characters.ui.panels.character_info_panel.CurrentCharacterInfoPanel`
  — сортирует наряд в панели информации и генерирует текстовое описание.

Порядок категорий фиксирован: от головы к аксессуарам. Неизвестные
категории уходят в конец, чтобы пользователь мог добавить свою и
при этом не сломать сортировку.
"""

from __future__ import annotations

CATEGORY_ORDER: dict[str, int] = {
    "Головной убор": 0,
    "Верх": 1,
    "Низ": 2,
    "Обувь": 3,
    "Аксессуары": 4,
    "Другое": 5,
}
"""Порядок категорий одежды для сортировки: голова → аксессуары.

Используется в :func:`~rpformatter.features.characters.domain.outfit.category_rank`.
Категории, которых здесь нет, получают ранг 999 и уходят в конец списка.
"""

CATEGORY_ORDER_LIST: list[str] = [
    "Головной убор", "Верх", "Низ", "Обувь", "Аксессуары", "Другое",
]
"""Тот же порядок, что в :data:`~rpformatter.features.characters.domain.outfit.CATEGORY_ORDER`,
но списком.

Нужен там, где важен порядок отображения, а не вес: например,
выпадающий список категорий в диалоге предмета
(:class:`~rpformatter.features.characters.ui.dialogs.character_editor.item_editor_dialog.ItemEditorDialog`)
и группировка в :func:`~rpformatter.features.characters.domain.outfit.format_outfit_summary`.
"""


def category_rank(category: str) -> int:
    """Возвращает вес категории для сортировки.

    Известные категории получают индекс из
    :data:`~rpformatter.features.characters.domain.outfit.CATEGORY_ORDER`,
    неизвестные — ``999`` (всегда в конце). Если в данных окажется
    пустая строка, она тоже уйдёт в конец.

    Args:
        category: Название категории.

    Returns:
        Числовой вес. Меньше — выше в списке.
    """
    return CATEGORY_ORDER.get(category, 999)


def sort_outfit_by_category(outfit: list[dict]) -> list[dict]:
    """Сортирует список предметов одежды по категории и имени.

    Возвращает новый список, исходный не мутируется. Сортировка
    двухуровневая:

    1. По весу категории (:func:`~rpformatter.features.characters.domain.outfit.category_rank`).
    2. Внутри категории — по имени в нижнем регистре (для стабильности
       при кириллице и латинице вперемешку).

    Args:
        outfit: Список предметов. Каждый — словарь с полями
            ``category`` и ``name``; отсутствующие поля трактуются как
            ``"Другое"`` и ``""`` соответственно.

    Returns:
        Новый отсортированный список.
    """
    return sorted(
        outfit,
        key=lambda item: (
            category_rank(item.get("category", "Другое")),
            item.get("name", "").lower(),
        ),
    )


def group_outfit_by_category(outfit: list[dict]) -> dict[str, list[dict]]:
    """Группирует предметы по категориям.

    Порядок категорий в результате — порядок первого появления в
    исходном списке. Внутри каждой категории порядок тоже сохраняется.

    Args:
        outfit: Список предметов.

    Returns:
        Словарь «категория → список предметов». Пустой, если на входе
        пустой список.
    """
    grouped: dict[str, list[dict]] = {}
    for item in outfit:
        grouped.setdefault(item.get("category", "Другое"), []).append(item)
    return grouped


def format_outfit_summary(outfit: list[dict], character_name: str) -> str:
    """Формирует текстовое описание внешнего вида персонажа.

    Используется кнопкой «Описать одежду» в
    :class:`~rpformatter.features.characters.ui.panels.character_info_panel.CurrentCharacterInfoPanel`.
    Результат — Markdown-подобный текст, который копируется в буфер
    обмена и вставляется в редактор как готовое описание.

    Формат строки:

    - ``• **Категория**: Название — описание``
    - Если описание пустое, блок после тире пропускается.

    Категории выводятся в порядке
    :data:`~rpformatter.features.characters.domain.outfit.CATEGORY_ORDER_LIST`.
    Категории, которых нет в этом списке, дописываются в конец в порядке
    появления в ``outfit`` — так пользовательская категория не теряется.

    Args:
        outfit: Список предметов. Каждый — словарь с полями ``category``,
            ``name`` и ``description``.
        character_name: Имя персонажа для заголовка.

    Returns:
        Многострочная строка, готовая к вставке в редактор.
    """
    grouped = group_outfit_by_category(outfit)
    lines: list[str] = [f"**Внешний вид {character_name}**", ""]

    def _emit(cat: str) -> None:
        for item in grouped[cat]:
            name = item.get("name", "—")
            desc = item.get("description", "").strip()
            line = f"• **{cat}**: {name}"
            if desc:
                line += f" — {desc}"
            lines.append(line)

    for cat in CATEGORY_ORDER_LIST:
        if cat in grouped:
            _emit(cat)

    for cat in grouped:
        if cat not in CATEGORY_ORDER_LIST:
            _emit(cat)

    return "\n".join(lines)