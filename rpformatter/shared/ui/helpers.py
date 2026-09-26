"""Помощники для построения типовых элементов UI.

Модуль содержит небольшие фабрики для виджетов, которые повторяются
в разных диалогах и панелях: заголовки секций, серые подсказки,
кнопки-иконки. Каждая функция — одна строка конфигурации виджета,
но она избавляет от копирования стилевых имён и настроек между
диалогами.

Плюс два текстовых помощника: :func:`shorten` для обрезки длинных
описаний в таблицах и :func:`gender_label` для перевода пола в
человекочитаемую строку.

Все виджеты создаются с ``objectName``, который подхватывается
QSS-стилями из :mod:`rpformatter.app.theme.qss`. Это ключевое
соглашение: стили не привязаны к конкретному классу, только к
objectName.
"""

from __future__ import annotations

import qtawesome as qta
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QLabel, QPushButton


def section_title(text: str) -> QLabel:
    """Создаёт заголовок секции.

    Виджет получает ``objectName="SectionTitle"`` — размер шрифта и
    цвет применяются через
    :func:`~rpformatter.app.theme.fonts.apply_panel_ui_fonts` при
    построении родительской панели.

    Args:
        text: Текст заголовка.

    Returns:
        Готовая метка.
    """
    label = QLabel(text)
    label.setObjectName("SectionTitle")
    return label


def field_hint(text: str) -> QLabel:
    """Создаёт серую подсказку под полем ввода.

    Виджет получает ``objectName="FieldHint"`` и перенос по словам —
    подсказки часто длиннее, чем ширина поля, и должны аккуратно
    обтекать.

    Args:
        text: Текст подсказки.

    Returns:
        Готовая метка.
    """
    label = QLabel(text)
    label.setObjectName("FieldHint")
    label.setWordWrap(True)
    return label


def icon_button(
        icon_name: str,
        tooltip: str,
        handler,
        *,
        danger: bool = False,
) -> QPushButton:
    """Создаёт кнопку-иконку без текста.

    Используется в тулбарах и списках, где подписи заняли бы слишком
    много места. Иконка берётся из :mod:`qtawesome`.

    Режим ``danger`` меняет цвет иконки на красноватый и
    ``objectName`` на ``DangerButton`` — для деструктивных действий
    вроде удаления. Стилевая разница подчёркивает, что действие
    небезопасно.

    Args:
        icon_name: Имя иконки в qtawesome (например,
            ``"fa5s.trash-alt"``).
        tooltip: Подсказка при наведении.
        handler: Функция-обработчик клика. Подключается к сигналу
            :attr:`~PySide6.QtWidgets.QPushButton.clicked`.
        danger: Если ``True``, кнопка оформляется как деструктивная.

    Returns:
        Настроенная кнопка.
    """
    btn = QPushButton()
    btn.setObjectName("DangerButton" if danger else "IconToolButton")
    btn.setIcon(qta.icon(icon_name, color="#fca5a5" if danger else "#d4d4d4"))
    btn.setIconSize(QSize(14, 14))
    btn.setToolTip(tooltip)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(handler)
    return btn


def shorten(text: str, limit: int = 40) -> str:
    """Обрезает текст до заданной длины с многоточием.

    Перед обрезкой схлопывает все пробельные символы (включая переводы
    строк) в одиночные пробелы — чтобы многострочный текст уместился
    в одну строку таблицы.

    Если результат помещается в лимит — возвращается как есть. Иначе
    обрезается до ``limit - 1`` символов, хвостовые пробелы
    отбрасываются, добавляется символ ``…``.

    Args:
        text: Исходный текст. ``None`` трактуется как пустая строка.
        limit: Максимальная длина результата, включая многоточие.

    Returns:
        Однострочный текст длиной не больше ``limit``.
    """
    one_line = " ".join((text or "").split())
    if len(one_line) <= limit:
        return one_line
    return one_line[: limit - 1].rstrip() + "…"


def gender_label(gender: str) -> str:
    """Преобразует код пола в человекочитаемую строку.

    Используется в таблицах лорбука, чтобы пользователь видел
    «Мужской» вместо ``"male"``. Неизвестные коды возвращаются как
    есть — это лучше, чем маскировать возможную ошибку в данных.

    Args:
        gender: Код пола: ``"male"``, ``"female"``, ``"other"`` или
            пустая строка. Другие значения пропускаются как есть.

    Returns:
        Русскоязычная подпись или исходное значение.
    """
    return {
        "male": "Мужской",
        "female": "Женский",
        "other": "Другой",
        "": "—",
    }.get(gender or "", gender or "—")
