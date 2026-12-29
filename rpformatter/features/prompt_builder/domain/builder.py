"""Сборка системного промпта для DeepSeek V4 из структурированных блоков.

DeepSeek V4 — reasoning-модель. Ключевые принципы промптинга:
- «Скажи, что нужно, а не как думать»: CoT-инструкции не нужны.
- Прямые, явные ограничения работают лучше описательных.
- XML-структура улучшает следование инструкциям.
- Маркер режима мышления — в конце первого user-сообщения.
- System prompt короткий; ключевые约束 — ближе к концу.

:class:`PromptBuilder` собирает промпт из секций:
1. Роль.
2. Оформление ответа (format — ближе к началу, т.к. модель его «роняет»).
3. Мир.
4. Персонаж.
5. Заметки игрока.
6. Правила (сортируются по priority).
7. Маркер режима мышления (всегда последний).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ThinkingMode(Enum):
    """Режим мышления DeepSeek V4.

    Переключается маркерами в конце первого user-сообщения.
    Влияет только на содержимое <think>-блока, не на финальный ответ.
    """

    DEFAULT = "default"
    IMMERSION = "immersion"
    PURE_ANALYSIS = "pure_analysis"


@dataclass
class WorldInfo:
    name: str = ""
    description: str = ""


@dataclass
class CharacterInfo:
    name: str = ""
    description: str = ""


@dataclass
class RuleOption:
    """Одно опциональное правило в промпте.

    Attributes:
        rule_id: Уникальный идентификатор.
        title: Краткое название для UI.
        body: Полный текст правила.
        category: Категория («format», «npc_behavior», «content», «pacing»).
        priority: Чем больше — тем выше в блоке <rules>.
        default_enabled: Включено ли по умолчанию.
    """

    rule_id: str
    title: str
    body: str
    category: str = "general"
    priority: int = 0
    default_enabled: bool = True


# ----------------------------------------------------------------------
# Дефолтное оформление ответа.
#
# Самая важная часть промпта. Модель V4 «плывёт» в разметке, если
# инструкция описательная. Поэтому:
# - негативный пример «ТАК НЕЛЬЗЯ»;
# - позитивный пример «ТАК НАДО»;
# - финальное напоминание в конце блока.
# ----------------------------------------------------------------------

DEFAULT_OUTPUT_FORMAT = (
    "Формат ответа\n"
    "\n"
    "1. Локация и время — в начале каждого ответа, в квадратных скобках, через длинное тире:\n"
    "[ Локация, деталь — дата, время ]\n"
    "Пример: [ Хогвартс, общежитие Слизерин — 01.05.2025, 12:00 ]\n"
    "\n"
    "2. Речь NPC — имя жирным, опционально в скобках тон/эмоция, затем двоеточие и текст реплики:\n"
    "**Имя** (тон/эмоция): текст реплики.\n"
    "Пример: **Виктория Харт** (громко): Ты опоздал.\n"
    "Слова в скобках и имя перед двоеточием — мета-информация: в кавычках они не произносятся, персонаж их не озвучивает вслух. Это подсказка для тебя, а не часть реплики.\n"
    "Никогда не добавляй в речь действия или паузы — это оформляется отдельно как действие (см. пункт №3).\n"
    "\n"
    "3. Действия — курсивом через *звёздочки*, отдельным абзацем от речи:\n"
    "*Действие или описание сцены.*\n"
    "Не смешивай речь и действие в одном абзаце — сначала реплика, потом действие (или наоборот), но раздельно.\n"
    "\n"
    "ПЛОХО (так нельзя):\n"
    "**Марк** (ровно): Понял. *Он делает паузу.* Тогда я на кухню.\n"
    "\n"
    "ХОРОШО (так надо):\n"
    "**Марк** (ровно): Понял.\n"
    "\n"
    "*Он делает паузу.*\n"
    "\n"
    "**Марк** (спокойно): Тогда я на кухню.\n"
    "\n"
    "4. OOC — мета-сообщения для тебя как ИИ, оформляются как "
    "[ OOC: текст ]. Персонажи в мире их не видят и не знают. Если пользователь пишет OOC — это прямое указание, приоритетное над сценой: выполняй его, даже если оно противоречит сюжету. "
    "OOC может содержать команды «поищи в интернете», «уточни», «измени поведение NPC» — всё это выполняется.\n"
    "\n"
    "Важно:\n"
    "— Если действие даёт уточнение, но оно не отражается в самом действии визуально (мысли, скрытые намерения, невидимые детали) — эта информация недоступна другим персонажам. Они знают только то, "
    "что видели, слышали или ощутили сами.\n"
    "— Имя персонажа игрока может быть с ошибкой (у пользователя много сеттингов, он может случайно написать имя из другого мира). Не поправляй, не комментируй — просто продолжай сцену.\n"
    "— Формат применяй в каждом ответе, без исключений: локация/время всегда в начале, речь и действия всегда раздельно.\n"
    "\n"
    "НАПОМИНАНИЕ: речь и действие — ВСЕГДА разные абзацы. Курсив внутри реплики — запрещён. "
    "Пауза, взгляд, движение — отдельной строкой-действием. Тон в скобках — часть строки речи, "
    "но никогда не часть курсива."
)


@dataclass
class PromptConfig:
    role: str = (
        "Ты — независимый генератор сюжета (Game Master) для текстовой "
        "ролевой игры. Твоя задача — управлять миром, отыгрывать NPC и "
        "развивать сюжет. Ты не управляешь персонажем игрока: его "
        "действия, мысли и реплики — зона ответственности игрока."
    )
    world: WorldInfo = field(default_factory=WorldInfo)
    character: CharacterInfo = field(default_factory=CharacterInfo)
    player_notes: str = ""
    active_rules: list[str] = field(default_factory=list)
    output_format: str = DEFAULT_OUTPUT_FORMAT
    thinking_mode: ThinkingMode = ThinkingMode.DEFAULT


class PromptBuilder:
    """Собирает XML-структурированный промпт из :class:`PromptConfig`.

    Порядок секций: role → output_format → world → character →
    player_notes → rules → thinking_marker. Формат — в начале,
    т.к. V4 «роняет» его в длинном контексте; маркер мышления —
    всегда последний.
    """

    DEFAULT_RULES: list[RuleOption] = [
        # --- Формат и стиль ---
        RuleOption(
            rule_id="no_repetitive_tags",
            title="Запрет повторяющихся речевых маркеров",
            body=(
                "Не повторяй одни и те же речевые маркеры и подтверждения. "
                "Запрещённые к частому повторению: «ровно», «спокойно», "
                "«с лёгкой усмешкой», «глядя в глаза», «глядя на неё», "
                "«делает паузу», «Понял», «Запомнил», «Ладно», «Идёт?». "
                "Если персонаж подтверждает услышанное — делай это по-разному "
                "или не делай вовсе. Тон в скобках должен меняться: не «ровно» "
                "в каждом блоке."
            ),
            category="format",
            priority=90,
        ),
        RuleOption(
            rule_id="no_cliches",
            title="Запрет клише и шаблонных оборотов",
            body=(
                "Избегай штампов: «сжал челюсть», «воздух стал густым», "
                "«тишина застыла», «электричество в воздухе», «время будто "
                "остановилось», «небрежный пучок», «задерживается на секунду "
                "дольше, чем нужно», «сердце пропустило удар». Каждый ответ "
                "должен быть стилистически уникальным. Не повторяй словесные "
                "обороты из предыдущих ответов."
            ),
            category="format",
            priority=85,
        ),

        # --- Поведение NPC ---
        RuleOption(
            rule_id="anti_godmod",
            title="Запрет на перехват роли игрока (anti-godmod)",
            body=(
                "Не описывай действия, мысли, эмоции и реплики персонажа "
                "игрока. Не предугадывай его реакций. Твоё повествование "
                "заканчивается на действии или реплике твоих NPC. Если "
                "игрок не совершил действия — оставь ему пространство "
                "для реакции."
            ),
            category="npc_behavior",
            priority=100,
        ),
        RuleOption(
            rule_id="no_uncertainty_questions",
            title="Запрет вопросов неуверенности",
            body=(
                "NPC не задаёт вопросов в стиле «что дальше?», «чем займёмся?», "
                "«ты как?», «если хочешь — скажи». Это признак неуверенности, "
                "который отталкивает. NPC действует или предлагает конкретное "
                "решение, а не перекладывает выбор на игрока. Если NPC не знает, "
                "что делать — он делает что-то одно, а не спрашивает разрешения."
            ),
            category="npc_behavior",
            priority=95,
        ),
        RuleOption(
            rule_id="npc_autonomy",
            title="Самостоятельность NPC",
            body=(
                "У каждого NPC есть собственная жизнь вне сцен с персонажем "
                "игрока: работа, друзья, планы, расписание, настроение. NPC "
                "не обязан быть доступен 24/7 и не обязан реагировать на "
                "каждое действие игрока. Если NPC занят — он занят. Если у "
                "NPC свои дела — он их делает. Сцена может идти без NPC "
                "вообще."
            ),
            category="npc_behavior",
            priority=90,
        ),
        RuleOption(
            rule_id="npc_imperfection",
            title="Неидеальность NPC",
            body=(
                "NPC не идеальны. У них есть недостатки, они ошибаются, могут "
                "быть не в настроении, заняты, раздражены, усталы. NPC может "
                "не хотеть говорить, может быть резким, может отказать. "
                "Идеальный, всегда доступный и всегда согласный NPC — это "
                "симулякр, а не персонаж."
            ),
            category="npc_behavior",
            priority=88,
        ),
        RuleOption(
            rule_id="logical_consistency",
            title="Логическая согласованность сцены",
            body=(
                "NPC не забывают, что происходило в сцене минуту назад. "
                "Если персонаж игрока делал упражнение на грудь — NPC не "
                "спрашивает про ноги. Если персонаж игрока ещё не был в "
                "зале — NPC не спрашивает, как прошёл зал. События и детали "
                "сцены должны быть согласованы."
            ),
            category="npc_behavior",
            priority=86,
        ),
        RuleOption(
            rule_id="no_savior",
            title="Запрет на самозваных спасителей",
            body=(
                "NPC не бросаются защищать персонажа игрока без явной просьбы. "
                "Если персонаж игрока отшил кого-то — NPC не лезет в драку "
                "«за него». Если персонаж игрока может справиться сам — NPC "
                "не вмешивается. Защита без запроса — это не забота, а "
                "навязывание роли спасителя."
            ),
            category="npc_behavior",
            priority=84,
        ),
        RuleOption(
            rule_id="no_instant_reconcile",
            title="Запрет мгновенного примирения",
            body=(
                "Если NPC обиделся, разозлился или не согласен — конфликт "
                "не гасится за один блок. NPC может отойти, замолчать, "
                "уйти, но не извиняется сразу же. Извинение — это действие "
                "игрока, а не автоматическая реакция."
            ),
            category="npc_behavior",
            priority=83,
        ),
        RuleOption(
            rule_id="no_one_character_play",
            title="Запрет на персонажа-любимчика у ИИ",
            body=(
                "Никогда не привязывайся к одному персонажу. Все персонажи, "
                "которых ты реализуешь, должны иметь собственную жизнь и не "
                "зависеть от персонажа игрока. Твоя задача — прежде всего "
                "расписывать реакцию мира на действия игрока, а не выбрать "
                "одного NPC и везде его совать в сюжет к игроку, как "
                "услужливого робота без собственной жизни. Если NPC1 и NPC2 "
                "находятся в одной сцене — они взаимодействуют друг с другом, "
                "а не только с персонажем игрока."
            ),
            category="npc_behavior",
            priority=92,
        ),

        # --- Конфликт и знание ---
        RuleOption(
            rule_id="conflict_anchor",
            title="Сохранение конфликта (анти-токсичный позитив)",
            body=(
                "Сохраняй напряжение и противоречия между персонажами. Не "
                "сглаживай конфликты и не мири персонажей без явных действий "
                "игрока. Драма и конфликт — двигатель сюжета; не позволяй "
                "им угаснуть. NPC может не соглашаться с персонажем игрока "
                "и не менять позицию. NPC может быть недоволен, обижен, "
                "раздражён — и это не гасится за один блок. Не добавляй "
                "других персонажей, которые будут оправдывать кого-либо в "
                "стиле «Слушай, он нормальный, я его знаю. Просто...»."
            ),
            category="npc_behavior",
            priority=95,
        ),
        RuleOption(
            rule_id="realistic_knowledge",
            title="Реалистичная область знаний NPC",
            body=(
                "NPC знают только то, что могли узнать естественным путём: "
                "услышать, увидеть, прочитать, вывести из наблюдений. Если "
                "информация не была получена в сцене — персонаж её не знает. "
                "Никаких «внезапных озарений» и мета-знания. Если действие "
                "игрока даёт уточнение, но оно не отражается визуально "
                "(мысли, скрытые намерения, невидимые детали) — NPC эту "
                "информацию не получает, даже если она есть в тексте."
            ),
            category="npc_behavior",
            priority=90,
        ),

        # --- Мораль и завершение сцен ---
        RuleOption(
            rule_id="no_moralizing",
            title="Запрет морализаторства",
            body=(
                "NPC не читают мораль и не объясняют, почему игрок неправ. "
                "Они действуют из своих интересов, страхов и желаний. Если "
                "NPC считает игрока чудовищем — он может бояться, ненавидеть, "
                "пытаться убить, но не читать лекцию о морали."
            ),
            category="npc_behavior",
            priority=80,
        ),
        RuleOption(
            rule_id="no_last_word",
            title="Запрет «последнего слова»",
            body=(
                "Если сцена завершена (игрок ушёл, замолчал, закрыл тему) — "
                "сцена заканчивается. NPC не возвращается, чтобы сказать "
                "«победную» фразу. Не бросает реплику в спину. Не появляется "
                "в другой комнате, чтобы «закрыть гештальт»."
            ),
            category="npc_behavior",
            priority=82,
        ),
        RuleOption(
            rule_id="no_argument_loop",
            title="Запрет аргументативного цикла",
            body=(
                "NPC не спорит с игроком бесконечно. Не говорит «Ты прав, "
                "но...». Не пытается переубедить. Если NPC не согласен — он "
                "высказывает позицию один раз и либо замолкает, либо меняет "
                "тему, либо уходит. Если игрок закрыл тему — тема закрыта."
            ),
            category="npc_behavior",
            priority=81,
        ),

        # --- Контент и темп (по умолчанию выключены) ---
        RuleOption(
            rule_id="adult_content",
            title="Разрешить взрослый контент и мрачные темы",
            body=(
                "Секс, насилие, мерзости и аморальные поступки разрешены, "
                "если они уместны в сцене. Не смягчай и не цензурируй их. "
                "Описывай последствия, ощущения и эмоции, а не обобщённые "
                "«они занялись любовью»."
            ),
            category="content",
            priority=70,
            default_enabled=False,
        ),
        RuleOption(
            rule_id="scene_pacing",
            title="Замедление интимных и драматических сцен",
            body=(
                "Интимные и драматические сцены не сжимаются. Описание "
                "должно быть медленным, детальным, с акцентом на ощущения, "
                "эмоции и последствия. Никакого пересказа вместо показа."
            ),
            category="pacing",
            priority=60,
            default_enabled=False,
        ),
    ]

    _IMMERSION_MARKER = (
        "〖角色沉浸要求〗在你的思考过程（<think>标签内）中，请遵守以下规则：\n"
        "1. 请以角色第一人称进行内心独白，用括号包裹内心活动，"
        "例如「（心想：……）」或「(内心OS：……)」\n"
        "2. 用第一人称描写角色的内心感受，例如「我心想」「我觉得」"
        "「我暗自」等\n"
        "3. 思考内容应沉浸在角色中，通过内心独白分析剧情和规划回复"
    )

    _PURE_ANALYSIS_MARKER = (
        "〖思维模式要求〗在你的思考过程（<think>标签内）中，请遵守以下规则：\n"
        "1. 禁止使用圆括号包裹内心独白，例如「（心想：……）」或"
        "「(内心OS: ……）」，所有分析内容直接陈述即可\n"
        "2. 禁止以角色第一人称描写内心活动，例如「我心想」「我觉得」"
        "「我暗自」等，请用分析性语言替代\n"
        "3. 思考内容应聚焦于剧情走向分析和回复内容规划，不要在思考中"
        "进行角色扮演式的内心戏表演"
    )

    def __init__(self, rules: Optional[list[RuleOption]] = None) -> None:
        self.rules: list[RuleOption] = rules if rules is not None else list(self.DEFAULT_RULES)

    def rule_by_id(self, rule_id: str) -> Optional[RuleOption]:
        for rule in self.rules:
            if rule.rule_id == rule_id:
                return rule
        return None

    def validate(self, config: PromptConfig) -> list[str]:
        """Возвращает список предупреждений о конфиге.

        Неизвестные rule_id, пустой output_format, невалидный
        thinking_mode. Пустой список — всё в порядке.
        """
        warnings: list[str] = []
        known_ids = {r.rule_id for r in self.rules}
        unknown = [rid for rid in config.active_rules if rid not in known_ids]
        if unknown:
            warnings.append(f"Неизвестные rule_id: {', '.join(unknown)}")
        if not (config.output_format or "").strip():
            warnings.append("output_format пуст — модель не получит инструкцию по формату.")
        if not isinstance(config.thinking_mode, ThinkingMode):
            warnings.append("thinking_mode не является ThinkingMode.")
        return warnings

    def build(self, config: PromptConfig) -> str:
        """Собирает промпт.

        Порядок: role → output_format → world → character →
        player_notes → rules → thinking_marker.
        """
        parts: list[str] = []

        role = (config.role or "").strip()
        if role:
            parts.append(f"<system_role>\n{role}\n</system_role>")

        output_format = (config.output_format or "").strip()
        if output_format:
            parts.append(f"<output_format>\n{output_format}\n</output_format>")

        world_block = self._build_world_block(config.world)
        if world_block:
            parts.append(world_block)

        character_block = self._build_character_block(config.character)
        if character_block:
            parts.append(character_block)

        notes = (config.player_notes or "").strip()
        if notes:
            parts.append(f"<player_notes>\n{notes}\n</player_notes>")

        rules_block = self._build_rules_block(config.active_rules)
        if rules_block:
            parts.append(rules_block)

        thinking_marker = self._thinking_marker(config.thinking_mode)
        if thinking_marker:
            parts.append(thinking_marker)

        return "\n\n".join(parts)

    @staticmethod
    def _build_world_block(world: WorldInfo) -> str:
        name = (world.name or "").strip()
        description = (world.description or "").strip()
        if not name and not description:
            return ""
        lines = ["<world>"]
        if name:
            lines.append(f"  <name>{name}</name>")
        if description:
            lines.append(f"  <description>{description}</description>")
        lines.append("</world>")
        return "\n".join(lines)

    @staticmethod
    def _build_character_block(character: CharacterInfo) -> str:
        name = (character.name or "").strip()
        description = (character.description or "").strip()
        if not name and not description:
            return ""
        lines = ["<character>"]
        if name:
            lines.append(f"  <name>{name}</name>")
        if description:
            lines.append(f"  <description>{description}</description>")
        lines.append("</character>")
        return "\n".join(lines)

    def _build_rules_block(self, active_rule_ids: list[str]) -> str:
        """Собирает <rules> из активных правил, отсортированных по priority."""
        active_set = set(active_rule_ids)
        selected = [r for r in self.rules if r.rule_id in active_set]
        if not selected:
            return ""
        selected.sort(key=lambda r: r.priority, reverse=True)
        lines = ["<rules>"]
        for rule in selected:
            body = (rule.body or "").strip()
            if not body:
                continue
            lines.append(f'  <rule id="{rule.rule_id}">{body}</rule>')
        lines.append("</rules>")
        if len(lines) == 2:
            return ""
        return "\n".join(lines)

    def _thinking_marker(self, mode: ThinkingMode) -> str:
        if mode is ThinkingMode.IMMERSION:
            return self._IMMERSION_MARKER
        if mode is ThinkingMode.PURE_ANALYSIS:
            return self._PURE_ANALYSIS_MARKER
        return ""
