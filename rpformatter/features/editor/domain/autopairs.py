from __future__ import annotations

from dataclasses import dataclass

PAIRS: dict[str, str] = {"(": ")", '"': '"', "*": "*"}


@dataclass(frozen=True)
class PairInsert:
    text: str
    cursor_offset: int  # смещение курсора от позиции ДО вставки


def handle_pair_insert(char: str, selected_text: str | None) -> PairInsert | None:
    closer = PAIRS.get(char)
    if closer is None:
        return None
    if selected_text:
        return PairInsert(text=f"{char}{selected_text}{closer}", cursor_offset=0)
    # одиночный символ: вставляем пару, курсор между ними
    return PairInsert(text=f"{char}{closer}", cursor_offset=1)


def should_delete_pair(plain: str, pos: int) -> bool:
    if pos <= 0 or pos >= len(plain):
        return False
    left = plain[pos - 1]
    return left in PAIRS and PAIRS[left] == plain[pos]
