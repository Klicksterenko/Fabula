from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InsertionTemplate:
    text: str
    cursor_offset: int = 0


def character_first_name(full_name: str) -> str:
    """Первое слово имени (без фамилии)."""
    return full_name.split(" ", 1)[0] if full_name else ""


def action_template(current_character: str) -> InsertionTemplate:
    """* Имя  * — действие."""
    name = character_first_name(current_character)
    return InsertionTemplate(text=f"* {name}  *", cursor_offset=3 + len(name))


def speech_template(current_character: str) -> InsertionTemplate:
    """Имя: — реплика."""
    name = current_character or "Незнакомец"
    return InsertionTemplate(text=f"{name}: ", cursor_offset=len(name) + 2)


def advanced_speech_template(current_character: str) -> InsertionTemplate:
    """Имя (): — расширенная реплика."""
    name = current_character or "Незнакомец"
    return InsertionTemplate(text=f"{name} (): ", cursor_offset=len(name) + 2)


def ooc_template() -> InsertionTemplate:
    """[ OOC:  ] — заметка вне персонажа."""
    return InsertionTemplate(text="[ OOC:  ]", cursor_offset=7)


def quote_text(raw_text: str) -> str:
    """Многострочная цитата с '❝ ' в начале каждой строки."""
    return "\n".join(f"❝ {line}" for line in raw_text.splitlines())
