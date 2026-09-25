from __future__ import annotations

CATEGORY_ORDER: dict[str, int] = {
    "Головной убор": 0,
    "Верх": 1,
    "Низ": 2,
    "Обувь": 3,
    "Аксессуары": 4,
    "Другое": 5,
}

CATEGORY_ORDER_LIST: list[str] = [
    "Головной убор", "Верх", "Низ", "Обувь", "Аксессуары", "Другое",
]


def category_rank(category: str) -> int:
    return CATEGORY_ORDER.get(category, 999)


def sort_outfit_by_category(outfit: list[dict]) -> list[dict]:
    return sorted(
        outfit,
        key=lambda item: (
            category_rank(item.get("category", "Другое")),
            item.get("name", "").lower(),
        ),
    )


def group_outfit_by_category(outfit: list[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    for item in outfit:
        grouped.setdefault(item.get("category", "Другое"), []).append(item)
    return grouped


def format_outfit_summary(outfit: list[dict], character_name: str) -> str:
    """Пошаговое описание внешнего вида с сохранением порядка категорий."""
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
