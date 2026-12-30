"""Сборка системного промпта для DeepSeek V4 из структурированных блоков.

Порядок блоков: роль → формат → мир → персонаж игрока → заметки → правила →
напоминание → маркер мышления. Формат идёт рано, главное повторяется в конце.

Теги намеренно без атрибутов: типографика редактора превратила бы их прямые
кавычки в «ёлочки».
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import Enum

from .rules import (
    DEFAULT_OUTPUT_FORMAT,
    DEFAULT_ROLE,
    DEFAULT_RULES,
    FINAL_REMINDER,
    RuleOption,
)

__all__ = [
    "DEFAULT_OUTPUT_FORMAT",
    "CharacterInfo",
    "PromptBuilder",
    "PromptConfig",
    "RuleOption",
    "ThinkingMode",
    "WorldInfo",
]


class ThinkingMode(Enum):
    """Стиль блока размышлений DeepSeek V4.

    Маркер ставится в конце первого сообщения, работает в режиме «Эксперт»
    и API и срабатывает не со стопроцентной вероятностью.
    """

    DEFAULT = "default"
    PURE_ANALYSIS = "pure_analysis"


_THINKING_MARKERS: dict[ThinkingMode, str] = {
    ThinkingMode.PURE_ANALYSIS: (
        "【思维模式要求】在你的思考过程（<think>标签内）中，请遵守以下规则：\n"
        "1. 禁止使用圆括号包裹内心独白，例如“（心想：……）”或“(内心OS：……)”，"
        "所有分析内容直接陈述即可\n"
        "2. 禁止以角色第一人称描写内心活动，例如“我心想”“我觉得”“我暗自”等，"
        "请用分析性语言替代\n"
        "3. 思考内容应聚焦于剧情走向分析和回复内容规划，不要在思考中进行"
        "角色扮演式的内心戏表演"
    ),
}


@dataclass(slots=True)
class WorldInfo:
    name: str = ""
    description: str = ""


@dataclass(slots=True)
class CharacterInfo:
    name: str = ""
    description: str = ""


@dataclass(slots=True)
class PromptConfig:
    role: str = DEFAULT_ROLE
    world: WorldInfo = field(default_factory=WorldInfo)
    character: CharacterInfo = field(default_factory=CharacterInfo)
    player_notes: str = ""
    active_rules: list[str] = field(default_factory=list)
    output_format: str = DEFAULT_OUTPUT_FORMAT
    thinking_mode: ThinkingMode = ThinkingMode.DEFAULT


def _block(tag: str, body: str) -> str:
    """Оборачивает непустой текст в тег, для пустого возвращает ``""``."""
    body = (body or "").strip()
    return f"<{tag}>\n{body}\n</{tag}>" if body else ""


def _entity_block(tag: str, name: str, description: str) -> str:
    """Блок мира или персонажа: имя и описание, пустое пропускается."""
    lines = (("Название", name.strip()), ("Описание", description.strip()))
    return _block(tag, "\n".join(f"{label}: {value}" for label, value in lines if value))


class PromptBuilder:
    """Собирает промпт из :class:`PromptConfig`."""

    DEFAULT_RULES: tuple[RuleOption, ...] = DEFAULT_RULES

    def __init__(self, rules: Iterable[RuleOption] | None = None) -> None:
        self.rules: list[RuleOption] = list(self.DEFAULT_RULES if rules is None else rules)

    def rule_by_id(self, rule_id: str) -> RuleOption | None:
        return next((rule for rule in self.rules if rule.rule_id == rule_id), None)

    def validate(self, config: PromptConfig) -> list[str]:
        """Возвращает предупреждения о конфиге; пустой список — всё в порядке."""
        warnings: list[str] = []
        known = {rule.rule_id for rule in self.rules}
        if unknown := [rid for rid in config.active_rules if rid not in known]:
            warnings.append(f"Неизвестные rule_id: {', '.join(unknown)}")
        if not config.output_format.strip():
            warnings.append("output_format пуст — модель не получит инструкцию по формату.")
        if not isinstance(config.thinking_mode, ThinkingMode):
            warnings.append("thinking_mode не является ThinkingMode.")
        return warnings

    def build(self, config: PromptConfig) -> str:
        """Собирает итоговый текст промпта, пропуская пустые блоки."""
        parts = (
            _block("system_role", config.role),
            _block("output_format", config.output_format),
            _entity_block("world", config.world.name, config.world.description),
            _entity_block(
                "player_character", config.character.name, config.character.description
            ),
            _block("player_notes", config.player_notes),
            _block("rules", self._render_rules(config.active_rules)),
            _block("reminder", FINAL_REMINDER),
            _THINKING_MARKERS.get(config.thinking_mode, ""),
        )
        return "\n\n".join(filter(None, parts))

    def _render_rules(self, active_ids: Iterable[str]) -> str:
        active = set(active_ids)
        selected = sorted(
            (rule for rule in self.rules if rule.rule_id in active),
            key=lambda rule: rule.priority,
            reverse=True,
        )
        return "\n".join(f"{n}. {rule.body}" for n, rule in enumerate(selected, 1))
