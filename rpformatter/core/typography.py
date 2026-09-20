"""Типографика русского текста для финальной сборки RP."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, fields


@dataclass
class TypographyOptions:
    """Тонкая настройка отдельных правил типографики."""

    normalize_line_endings: bool = True
    trim_trailing_spaces: bool = True
    collapse_spaces: bool = True
    remove_space_before_punctuation: bool = True
    add_space_after_punctuation: bool = True
    ellipsis_from_dots: bool = True
    collapse_ellipsis: bool = True
    dash_paragraph_start: bool = True
    hyphen_to_em_dash: bool = True
    nested_quotes: bool = True
    space_before_parenthesis: bool = True
    trim_inside_parentheses: bool = True
    trim_before_closing_parenthesis: bool = True
    space_after_closing_parenthesis: bool = True
    exclamation_before_dash: bool = True
    merge_dot_ellipsis: bool = True
    trim_spaces_before_newline: bool = True
    collapse_blank_lines: bool = True
    asterisk_spacing: bool = True
    guillemet_spacing: bool = True
    ellipsis_spacing: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> TypographyOptions:
        opts = cls()
        allowed = {f.name for f in fields(cls)}
        for key, value in data.items():
            if key in allowed:
                setattr(opts, key, bool(value))
        return opts

    def to_dict(self) -> dict[str, bool]:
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


def _add_space_after_punctuation(text: str) -> str:
    """
    Пробел после знаков препинания, кроме:
    - точки (.)
    - пар ?! и !?
    - цифр и закрывающих скобок сразу после знака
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
    """Улучшает типографику русского текста с учётом настроек."""
    opts = options or TypographyOptions()
    if not text or not text.strip():
        return text.strip()

    if opts.normalize_line_endings:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    if opts.trim_trailing_spaces:
        text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    if opts.collapse_spaces:
        text = re.sub(r" {2,}", " ", text)

    if opts.remove_space_before_punctuation:
        text = re.sub(r"\s+([,.;:!?…)])", r"\1", text)
    if opts.add_space_after_punctuation:
        text = _add_space_after_punctuation(text)

    if opts.ellipsis_from_dots:
        text = re.sub(r"\.{2,}", "…", text)
    if opts.collapse_ellipsis:
        text = re.sub(r"…{2,}", "…", text)

    if opts.dash_paragraph_start:
        text = re.sub(r"^\s*[-–—]\s*", "\n\n— ", text, flags=re.MULTILINE)
    if opts.hyphen_to_em_dash:
        text = re.sub(r"(?<=\s)-(?=\s)", "—", text)

    if opts.nested_quotes:
        text = process_nested_quotes(text)

    if opts.space_before_parenthesis:
        text = re.sub(r"([^\s([{<«])\s*\(", r"\1 (", text)
    if opts.trim_inside_parentheses:
        text = re.sub(r"\(\s+", "(", text)
    if opts.trim_before_closing_parenthesis:
        text = re.sub(r"\s+\)", ")", text)
    if opts.space_after_closing_parenthesis:
        text = re.sub(r"\)([^\s.,;:!?)}\]»…])", r") \1", text)

    if opts.exclamation_before_dash:
        text = re.sub(r"([!?…])\s*([—…])", r"\1 \2", text)
    if opts.merge_dot_ellipsis:
        text = re.sub(r"\.\s*…", "…", text)

    if opts.trim_spaces_before_newline:
        text = re.sub(r"[ \t]+\n", "\n", text)
    if opts.collapse_blank_lines:
        text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)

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
    """
    Преобразует двойные кавычки " в «» и "" с учётом вложенности.
    Внешний уровень — « », внутренний — " ".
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

    while stack:
        last_quote = stack.pop()
        result.append('»' if last_quote == '«' else '"')

    return ''.join(result)
