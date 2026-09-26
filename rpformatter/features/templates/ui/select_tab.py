"""Вкладка выбора шаблона.

Внутри попапа шаблонов (:class:`~rpformatter.features.templates.ui.templates_popup.TemplatesPopup`)
это первая вкладка — основная рабочая область. Слева-сверху
поиск, под ним список шаблонов, ниже — предпросмотр и параметры.

Параметры — динамически создаваемые выпадающие списки для каждого
уникального плейсхолдера ``{CharacterN}`` в выбранном шаблоне.
Плейсхолдеры ``{CurrentCharacter}`` и ``{CurrentCharacterS}``
разрешаются автоматически из контекста и в списках не показываются.

Предпросмотр перерисовывается при каждом изменении: выбор другого
шаблона, выбор персонажа в списке, смена активного сеттинга.
Итоговый текст берётся из предпросмотра и вставляется в редактор
по кнопке «Вставить в текст».
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from rpformatter.core.stores.characters_store import CharactersStore
from rpformatter.core.stores.templates_store import TemplatesStore
from rpformatter.features.editor.ui.actions import insert_text
from rpformatter.features.templates.domain.placeholders import (
    extract_character_placeholders,
    render_template,
)


class SelectTemplateTab(QWidget):
    """Вкладка выбора шаблона: поиск, список, предпросмотр, параметры.

    Параметры (выпадающие списки персонажей) создаются динамически
    при выборе шаблона и удаляются при смене. Если в шаблоне нет
    плейсхолдеров ``{CharacterN}``, блок параметров скрывается.

    Вкладка не хранит шаблоны и персонажей — она работает с двумя
    сторами, переданными снаружи. При смене сеттинга
    :meth:`set_prompt_key` переключает источник данных для
    выпадающих списков.
    """

    def __init__(
            self,
            characters_store: CharactersStore,
            templates_store: TemplatesStore,
            parent: QWidget | None = None,
    ) -> None:
        """Создаёт вкладку с двумя сторами.

        Args:
            characters_store: Стор персонажей. Нужен для получения
                списка имён в выпадающих списках и текущего персонажа
                для системных плейсхолдеров.
            templates_store: Стор шаблонов.
            parent: Родительский виджет.
        """
        super().__init__(parent)
        self._characters_store = characters_store
        self._templates_store = templates_store
        self._prompt_key = ""
        self._editor = None
        self._current_template: Optional[dict] = None
        self._character_combos: dict[str, QComboBox] = {}

        self._build_ui()

    # ---------------------------------------------------------- публичное

    def set_editor(self, editor) -> None:
        """Задаёт редактор, в который будет вставляться шаблон.

        Вызывается при открытии попапа, чтобы кнопка «Вставить в текст»
        работала с активной вкладкой редактора.

        Args:
            editor: Виджет :class:`SmartTextEdit` или ``None``, если
                активного редактора нет.
        """
        self._editor = editor

    def set_prompt_key(self, prompt_key: str) -> None:
        """Переключает источник данных для выпадающих списков.

        При смене сеттинга обновляется список персонажей и
        перерисовывается предпросмотр текущего шаблона (если он
        выбран), потому что подставляемые имена могли измениться.

        Args:
            prompt_key: Название активного сеттинга.
        """
        self._prompt_key = prompt_key
        self._refresh_character_combos()
        self._update_preview()

    def refresh_list(self) -> None:
        """Перестраивает список шаблонов.

        Подключается к сигналу :attr:`ManageTemplatesTab.changed`:
        при любом изменении во вкладке «Управление» список здесь
        должен обновиться.

        Если текущий шаблон удалён — выбор сбрасывается, предпросмотр
        очищается.
        """
        self._populate(self.search_edit.text())

    # ---------------------------------------------------------- UI

    def _build_ui(self) -> None:
        """Собирает интерфейс вкладки.

        Раскладка сверху вниз:

        1. Поле поиска.
        2. Список шаблонов.
        3. Прокручиваемая область с предпросмотром и параметрами.
        4. Кнопка «Вставить в текст».
        """
        layout = QVBoxLayout(self)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск шаблонов...")
        self.search_edit.textChanged.connect(self._populate)
        layout.addWidget(self.search_edit)

        self._list = QListWidget()
        self._list.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self._list)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)

        content_layout.addWidget(QLabel("Предпросмотр:"))
        self._preview = QTextEdit()
        self._preview.setReadOnly(True)
        content_layout.addWidget(self._preview)

        content_layout.addWidget(QLabel("Параметры:"))
        self._combos_container = QWidget()
        self._combos_layout = QVBoxLayout(self._combos_container)
        self._combos_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self._combos_container)

        scroll.setWidget(content)
        layout.addWidget(scroll)

        insert_btn = QPushButton("Вставить в текст")
        insert_btn.clicked.connect(self._insert_current)
        layout.addWidget(insert_btn)

        self._combos_container.setVisible(False)

    # ---------------------------------------------------------- список

    def _populate(self, filter_text: str = "") -> None:
        """Заполняет список шаблонов с учётом фильтра.

        Поиск идёт по названию и тексту шаблона, без учёта регистра.
        Пустой запрос показывает все шаблоны.

        Данные шаблона (не только имя) сохраняются в ``UserRole`` —
        чтобы не искать их в сторе при каждом изменении выделения.

        Args:
            filter_text: Текст фильтра.
        """
        self._list.clear()
        needle = (filter_text or "").lower()
        for tmpl in self._templates_store.get_all():
            if needle and needle not in tmpl["name"].lower() and needle not in tmpl["text"].lower():
                continue
            item = QListWidgetItem(tmpl["name"])
            item.setData(Qt.ItemDataRole.UserRole, tmpl)
            self._list.addItem(item)

    def _on_selection_changed(self) -> None:
        """Реагирует на выбор другого шаблона в списке.

        Пересоздаёт выпадающие списки параметров и обновляет
        предпросмотр. Если выделение снято — очищает всё.
        """
        current = self._list.currentItem()
        if current is None:
            self._current_template = None
            self._preview.clear()
            self._clear_combos()
            return
        self._current_template = current.data(Qt.ItemDataRole.UserRole)
        self._refresh_character_combos()
        self._update_preview()

    # ---------------------------------------------------------- комбобоксы

    def _refresh_character_combos(self) -> None:
        """Создаёт выпадающие списки для плейсхолдеров текущего шаблона.

        На каждый уникальный ``{CharacterN}`` — свой список.
        Списки делаются редактируемыми: пользователь может ввести
        имя персонажа, которого нет в текущем списке управляемых.
        Это удобно для шаблонов, где подставляются эпизодические
        персонажи.

        Если в шаблоне нет плейсхолдеров — блок параметров скрывается.
        """
        self._clear_combos()
        if self._current_template is None:
            return

        placeholders = extract_character_placeholders(self._current_template["text"])
        if not placeholders:
            return

        characters = self._available_characters()

        for placeholder in placeholders:
            label = QLabel(f"{placeholder}:")
            combo = QComboBox()
            combo.setEditable(True)
            combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            combo.addItems(characters)
            combo.currentTextChanged.connect(self._update_preview)
            self._combos_layout.addWidget(label)
            self._combos_layout.addWidget(combo)
            self._character_combos[placeholder] = combo

        self._combos_layout.addStretch()
        self._combos_container.setVisible(True)

    def _clear_combos(self) -> None:
        """Удаляет все выпадающие списки параметров.

        Каждый виджет удаляется через :meth:`deleteLater`, а не
        удалением напрямую — безопаснее с точки зрения Qt. Словарь
        :attr:`_character_combos` очищается сразу, чтобы обработчики
        не обращались к удалённым виджетам.
        """
        while self._combos_layout.count():
            child = self._combos_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.deleteLater()
        self._character_combos.clear()
        self._combos_container.setVisible(False)

    def _available_characters(self) -> list[str]:
        """Возвращает список имён управляемых персонажей сеттинга.

        Пустой список, если стор или ключ сеттинга недоступны —
        выпадающие списки создадутся пустыми, но редактируемыми,
        так что пользователь всё равно сможет ввести имя вручную.
        """
        if not (self._characters_store and self._prompt_key):
            return []
        return list(self._characters_store.get_snapshot(self._prompt_key).characters)

    # ---------------------------------------------------------- предпросмотр

    def _current_character_values(self) -> dict[str, str]:
        """Системные плейсхолдеры, разрешаемые автоматически.

        Возвращает карту ``{CurrentCharacter: <полное имя>, CurrentCharacterS: <первое слово>}``.
        Второй плейсхолдер нужен для случаев, когда в шаблоне уместно
        только имя без фамилии (например, «Кристина улыбнулась»).

        Если персонаж не выбран или стор недоступен — оба значения
        пустые.
        """
        if not (self._characters_store and self._prompt_key):
            return {"CurrentCharacter": "", "CurrentCharacterS": ""}
        current = self._characters_store.get_snapshot(self._prompt_key).current_character or ""
        first_name = current.split(" ", 1)[0] if current else ""
        return {"CurrentCharacter": current, "CurrentCharacterS": first_name}

    def _collect_values(self) -> dict[str, str]:
        """Собирает все значения плейсхолдеров для подстановки.

        Системные значения берутся из контекста, пользовательские —
        из выпадающих списков.

        Returns:
            Карта имён плейсхолдеров в их значения.
        """
        values = self._current_character_values()
        for placeholder, combo in self._character_combos.items():
            values[placeholder] = combo.currentText()
        return values

    def _update_preview(self) -> None:
        """Перерисовывает предпросмотр с текущими значениями.

        Вызывается при выборе шаблона, изменении любого выпадающего
        списка и смене сеттинга.
        """
        if self._current_template is None:
            self._preview.clear()
            return
        rendered = render_template(self._current_template["text"], self._collect_values())
        self._preview.setPlainText(rendered)

    # ---------------------------------------------------------- вставка

    def _insert_current(self) -> None:
        """Вставляет итоговый текст из предпросмотра в редактор.

        Вставляется именно результат рендеринга, а не исходный шаблон
        с плейсхолдерами. Если редактора нет — показывает
        предупреждение. Пустой предпросмотр игнорируется.
        """
        if self._current_template is None:
            return
        if self._editor is None:
            QMessageBox.warning(self, "Ошибка", "Нет активного редактора для вставки.")
            return
        text = self._preview.toPlainText()
        if text:
            insert_text(self._editor, text)
