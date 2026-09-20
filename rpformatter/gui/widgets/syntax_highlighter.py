from PySide6.QtCore import QRegularExpression
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat


class RPSyntaxHighlighter(QSyntaxHighlighter):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rules: list[tuple[QRegularExpression, QTextCharFormat]] = []
        self._init_formats()
        self._init_rules()

    def _init_formats(self):
        """
        Спокойная тёмная палитра с фиолетовым акцентом.
        Вдохновлено theme.py + мягкими фиолетовыми тонами (violet/purple из Tailwind).
        Ничего кричащего — только приятная атмосфера для ролевой игры.
        """

        # ── Имя персонажа (главный визуальный акцент)
        self.character_name_format = QTextCharFormat()
        self.character_name_format.setForeground(QColor("#a78bfa"))  # violet-400
        self.character_name_format.setFontWeight(QFont.Weight.Bold)

        # ── *Действия* — основной фиолетовый акцент
        self.action_format = QTextCharFormat()
        self.action_format.setForeground(QColor("#c084fc"))  # purple-400

        # ── OOC — «вне сцены», приглушённый
        self.ooc_format = QTextCharFormat()
        self.ooc_format.setForeground(QColor("#94a3b8"))  # slate-400

        # ── [Метки]
        self.meta_format = QTextCharFormat()
        self.meta_format.setForeground(QColor("#71717a"))  # zinc-500

        # ── Цитаты
        self.quote_format = QTextCharFormat()
        self.quote_format.setForeground(QColor("#cbd5e1"))  # чуть светлее
        self.quote_format.setFontItalic(True)

        # ── (Эмоции) внутри реплик
        self.emotion_format = QTextCharFormat()
        self.emotion_format.setForeground(QColor("#b4a4e0"))  # soft purple

        # ── Warning — жёлтая подсветка ← добавлено
        self.warning_format = QTextCharFormat()
        self.warning_format.setForeground(QColor("#facc15"))  # yellow-500

    def _init_rules(self):
        case_insensitive = QRegularExpression.CaseInsensitiveOption

        # 1. Сначала общие мета‑теги (фоновая окраска)
        self.add_rule(
            QRegularExpression(r"\[[^\]\n]{1,64}\]"),
            self.meta_format,
        )

        # 2. Специфичные OOC – перекроют мета‑тег
        self.add_rule(
            QRegularExpression(r"\[\s*OOC\b[^\]]*\]", case_insensitive),
            self.ooc_format,
        )

        # 3. Warning – ещё более специфичный
        self.add_rule(
            QRegularExpression(r"\[\s*Warning\s*:[^\]]*\]", case_insensitive),
            self.warning_format,
        )

        # 4. Имена персонажей (с защитой от ложных срабатываний внутри [ ])
        #    (?<!\[) – перед именем не должно быть открывающей квадратной скобки
        name_prefix = r"(?<!\[)"
        self.add_rule(
            QRegularExpression(
                name_prefix + r"^\s*[A-Za-zА-ЯЁа-яё][A-Za-zА-ЯЁа-яё0-9 _\-]{0,48}\s*:(?=\s)"
            ),
            self.character_name_format,
        )
        self.add_rule(
            QRegularExpression(
                name_prefix + r"^\s*[A-Za-zА-ЯЁа-яё][^:\n]{0,48}\([^)]{1,48}\)\s*:(?=\s)"
            ),
            self.character_name_format,
        )

        # 5. Эмоции внутри реплики
        self.add_rule(
            QRegularExpression(r"\([^)\n]{1,64}\)(?=\s*:)"), self.emotion_format
        )

        # 6. Действия *текст*
        self.add_rule(QRegularExpression(r"\*[^*\n]+?\*"), self.action_format)

        # 8. Цитаты, начинающиеся с "❝ "
        self.add_rule(
            QRegularExpression(r"^❝ .*"),
            self.quote_format,
        )

    def add_rule(self, pattern: QRegularExpression, fmt: QTextCharFormat):
        self.rules.append((pattern, fmt))

    def highlightBlock(self, text: str):
        for pattern, fmt in self.rules:
            it = pattern.globalMatch(text)
            while it.hasNext():
                match = it.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), fmt)
