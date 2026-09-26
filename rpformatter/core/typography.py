"""Типографика русского текста для финальной сборки RP.

Модуль — часть **домена**: содержит чистые функции без зависимости
от Qt. Его используют две фичи:

- **editor** — при сборке текста по :kbd:`Ctrl+Enter`
  (:func:`~rpformatter.features.editor.domain.formatting.apply_typography`).
- **settings** — диалог настроек приложения показывает чекбоксы
  для каждого правила (см. :data:`TYPOGRAPHY_RULE_LABELS`).

Пайплайн :func:`improve_typography` состоит из ~20 независимых правил.
Каждое можно отключить через :class:`TypographyOptions`. Правила
применяются последовательно, и **порядок имеет значение**: например,
если сначала применить «пробел после запятой», а потом «схлопывание
пробелов», можно получить двойные пробелы в местах, где их не было.
Не меняйте порядок вызовов без причины.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, fields


@dataclass
class TypographyOptions:
    """Набор флагов для отдельных правил типографики.

    Один флаг = одно правило. Поля соответствуют ключам в
    :data:`TYPOGRAPHY_RULE_LABELS`. Все флаги включены по умолчанию —
    «выключено» означает «не трогать текст в этом аспекте».

    Сохраняется в настройках через :meth:`to_dict`, читается через
    :meth:`from_dict`. Прямая сериализация через ``dataclasses.asdict``
    тоже работает, но :meth:`from_dict` устойчив к отсутствующим
    и лишним полям.
    """

    # --- Базовая очистка ---
    normalize_line_endings: bool = True
    trim_trailing_spaces: bool = True
    collapse_spaces: bool = True
    remove_space_before_punctuation: bool = True
    add_space_after_punctuation: bool = True

    # --- Многоточие ---
    ellipsis_from_dots: bool = True
    collapse_ellipsis: bool = True
    merge_dot_ellipsis: bool = True
    ellipsis_spacing: bool = True

    # --- Тире и кавычки ---
    dash_paragraph_start: bool = True
    hyphen_to_em_dash: bool = True
    nested_quotes: bool = True
    guillemet_spacing: bool = True

    # --- Скобки ---
    space_before_parenthesis: bool = True
    trim_inside_parentheses: bool = True
    trim_before_closing_parenthesis: bool = True
    space_after_closing_parenthesis: bool = True

    # --- Прочее ---
    exclamation_before_dash: bool = True
    trim_spaces_before_newline: bool = True
    collapse_blank_lines: bool = True
    asterisk_spacing: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> TypographyOptions:
        """Создаёт объект из словаря, игнорируя неизвестные ключи.

        Отсутствующие ключи остаются со значениями по умолчанию. Все
        значения приводятся к ``bool`` — на случай, если в JSON
        лежали ``0``/``1`` или строки.

        Args:
            data: Словарь, обычно полученный из ``json.loads`` или
                из :meth:`to_dict`.

        Returns:
            Новый экземпляр с применёнными переопределениями.
        """
        opts = cls()
        allowed = {f.name for f in fields(cls)}
        for key, value in data.items():
            if key in allowed:
                setattr(opts, key, bool(value))
        return opts

    def to_dict(self) -> dict[str, bool]:
        """Возвращает словарь со всеми флагами.

        Порядок ключей соответствует порядку полей в dataclass, что
        делает JSON читаемым при ручном просмотре.
        """
        return asdict(self)


TYPOGRAPHY_RULE_LABELS: dict[str, str] = {
    "normalize_line_endings": "Нормализовать переводы строк (CRLF → LF)",
    "trim_trailing_spaces": "Убирать пробелы в конце строк",
    "collapse_spaces": "Схлопывать повторяющиеся пробелы",
    "remove_space_before_punctuation": "Убирать пробел перед знаками препинания",
    "add_space_after_punctuation": "Добавлять пробел после , ; : ! ? … (не после точки; ?! и !? без пробела)",
    "ellipsis_from_dots": "Заменять ... на многоточие (…)",
    "collapse_ellipsis": "Схлопывать повторяющиеся …",
    "dash_paragraph_start": "Тире в начале абзаца (— )",
    "hyphen_to_em_dash": "Дефис между пробелами → длинное тире (—)",
    "nested_quotes": "Вложенные кавычки « » и \" \"",
    "space_before_parenthesis": "Пробел перед открывающей скобкой",
    "trim_inside_parentheses": "Убирать пробел сразу после (",
    "trim_before_closing_parenthesis": "Убирать пробел перед )",
    "space_after_closing_parenthesis": "Пробел после ) перед словом",
    "exclamation_before_dash": "Пробел между ! ? … и тире",
    "merge_dot_ellipsis": "Объединять . … в …",
    "trim_spaces_before_newline": "Убирать пробелы перед переводом строки",
    "collapse_blank_lines": "Не более одной пустой строки подряд",
    "asterisk_spacing": "Пробелы вокруг *действий*",
    "guillemet_spacing": "Убирать пробелы у «ёлочек»",
    "ellipsis_spacing": "Пробелы вокруг …",
}
"""Человекочитаемые подписи для правил. Используются в диалоге
настроек приложения для генерации чекбоксов.

Ключ — имя поля :class:`TypographyOptions`, значение — текст для UI.
"""


def _add_space_after_punctuation(text: str) -> str:
    """Ставит пробел после знака препинания, если его там нет.

    Отдельная функция, потому что правило нетривиальное: пробел
    добавляется после ``, ; : ! ? …``, но **не после** точки — она
    часто встречается в сокращениях и аббревиатурах.

    Дополнительные исключения:

    - Парные знаки ``?!`` и ``!?`` остаются слитными.
    - Знаки не отделяются пробелом, если следующий символ — цифра
      или закрывающая скобка (``[1]``, ``[2,3]``, ``(см. ниже)``).

    Args:
        text: Исходный текст.

    Returns:
        Текст с проставленными пробелами.

    Note:
        Правило применяется ко всему тексту одним проходом. Если
        после него применить :func:`_collapse_spaces`, двойные
        пробелы не возникнут.
    """

    def repl(match: re.Match[str]) -> str:
        punct, nxt = match.group(1), match.group(2)
        if punct == "?" and nxt == "!":
            return match.group(0)
        if punct == "!" and nxt == "?":
            return match.group(0)
        return f"{punct} {nxt}"

    return re.sub(
        r"([,;:!?…])(?![0-9)\]])([^\s\n])",
        repl,
        text,
    )


def improve_typography(text: str, options: TypographyOptions | None = None) -> str:
    """Применяет к тексту весь пайплайн типографики.

    Правила применяются в **фиксированном порядке**. Комментарии ниже
    показывают логические группы, но менять порядок нельзя: каждая
    группа опирается на результат предыдущей.

    Args:
        text: Исходный текст. Пробелы в конце обрезаются.
        options: Набор флагов. Если ``None`` — применяются все правила
            с параметрами по умолчанию.

    Returns:
        Оттипографированный текст без пробелов по краям. Пустая
        строка, если на входе была пустая.
    """
    opts = options or TypographyOptions()
    if not text or not text.strip():
        return text.strip()

    # --- Базовая очистка ---
    if opts.normalize_line_endings:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    if opts.trim_trailing_spaces:
        text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    if opts.collapse_spaces:
        text = re.sub(r" {2,}", " ", text)

    # --- Знаки препинания ---
    if opts.remove_space_before_punctuation:
        text = re.sub(r"\s+([,.;:!?…)])", r"\1", text)
    if opts.add_space_after_punctuation:
        text = _add_space_after_punctuation(text)

    # --- Многоточие ---
    if opts.ellipsis_from_dots:
        text = re.sub(r"\.{2,}", "…", text)
    if opts.collapse_ellipsis:
        text = re.sub(r"…{2,}", "…", text)

    # --- Тире ---
    if opts.dash_paragraph_start:
        text = re.sub(r"^\s*[-–—]\s*", "\n\n— ", text, flags=re.MULTILINE)
    if opts.hyphen_to_em_dash:
        text = re.sub(r"(?<=\s)-(?=\s)", "—", text)

    # --- Кавычки ---
    if opts.nested_quotes:
        text = process_nested_quotes(text)

    # --- Скобки ---
    if opts.space_before_parenthesis:
        text = re.sub(r"([^\s([{<«])\s*\(", r"\1 (", text)
    if opts.trim_inside_parentheses:
        text = re.sub(r"\(\s+", "(", text)
    if opts.trim_before_closing_parenthesis:
        text = re.sub(r"\s+\)", ")", text)
    if opts.space_after_closing_parenthesis:
        text = re.sub(r"\)([^\s.,;:!?)}\]»…])", r") \1", text)

    # --- Взаимодействие знаков ---
    if opts.exclamation_before_dash:
        text = re.sub(r"([!?…])\s*([—…])", r"\1 \2", text)
    if opts.merge_dot_ellipsis:
        text = re.sub(r"\.\s*…", "…", text)

    # --- Отступы и пустые строки ---
    if opts.trim_spaces_before_newline:
        text = re.sub(r"[ \t]+\n", "\n", text)
    if opts.collapse_blank_lines:
        text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)

    # --- Звёздочки и ёлочки ---
    if opts.asterisk_spacing:
        text = re.sub(r"(?<!\w)\*([^* \n][^*]*[^* \n])\*(?!\w)", r"* \1 *", text)

    if opts.guillemet_spacing:
        text = re.sub(r"«\s+", "«", text)
        text = re.sub(r"\s+»", "»", text)
    if opts.ellipsis_spacing:
        text = re.sub(r"\s+…", "…", text)
        text = re.sub(r"…(?=[^\s\n.,;:!?…)\]»}])", "… ", text)

    return text.strip()


def process_nested_quotes(text: str) -> str:
    """Расставляет «ёлочки» и вложенные кавычки.

    Простой алгоритм: одиночный символ ``"`` заменяется либо на ``«``,
    либо на ``»`` в зависимости от позиции в строке. Уровни вложенности
    отслеживаются стеком:

    - Первая кавычка в тексте — открывающая, превращается в ``«``.
    - Если внутри уже открыты ``«``, следующая ``"`` считается
      открывающей для второго уровня и остаётся как ``"``.
    - Закрывающие кавычки восстанавливаются из стека.

    Эвристика открытия/закрытия:

    - Если перед кавычкой стоит буква/цифра или знак препинания
      (``.,;:!?)]}"»``) — кавычка считается закрывающей.
    - Если после кавычки стоит пробел или знак препинания — тоже
      закрывающая.
    - Иначе — открывающая.

    .. warning::
       Алгоритм **не разбирает** ситуации, где кавычка стоит внутри
       другой пары, но нет пробелов: ``"он сказал "привет""`` может
       быть распарсен неправильно. Для RP-текста этого достаточно,
       потому что диалоги обычно разделены пробелами и знаками.

    Незакрытые кавычки в конце текста автоматически закрываются
    (стек дрейнится).

    Args:
        text: Исходный текст с прямыми кавычками.

    Returns:
        Текст с расставленными «ёлочками» и вложенными кавычками.
    """
    result: list[str] = []
    stack: list[str] = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]
        if ch == '"':
            if stack:
                prev_char = text[i - 1] if i > 0 else None
                next_char = text[i + 1] if i + 1 < n else None

                prev_closing = prev_char and (prev_char.isalnum() or prev_char in '.,;:!?)]}"»')
                next_closing = next_char and (next_char in ' \t\n.,;:!?)]}»')

                is_closing = True if prev_closing or next_closing or not next_char else False
            else:
                is_closing = False

            if is_closing:
                last_quote = stack.pop()
                result.append('»' if last_quote == '«' else '"')
            else:
                if not stack:
                    stack.append('«')
                    result.append('«')
                else:
                    stack.append('"')
                    result.append('"')
            i += 1
        else:
            result.append(ch)
            i += 1

    # Незакрытые кавычки — закрываем принудительно
    while stack:
        last_quote = stack.pop()
        result.append('»' if last_quote == '«' else '"')

    return ''.join(result)
