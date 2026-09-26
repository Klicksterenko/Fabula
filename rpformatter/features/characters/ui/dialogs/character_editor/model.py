"""Модель редактора персонажа: гардероб, пресеты, текущий наряд.

Класс :class:`CharacterEditorModel` — это вся бизнес-логика редактора,
отделённая от виджетов. Она ничего не знает про Qt-виджеты и сигналит
об изменениях тремя сигналами. Диалог
:class:`~rpformatter.features.characters.ui.dialogs.character_editor.dialog.CharacterEditorDialog`
только подписывается на них и обновляет панели.

Почему так: у редактора множество инвариантов (уникальность имён,
каскадные обновления пресетов и наряда при правке предмета), и
размазывать их по обработчикам кнопок — прямой путь к рассинхронизации
состояния. Вся логика живёт здесь и вызывается через публичные методы.

Модель работает на копии данных, полученных из
:class:`~rpformatter.core.stores.characters_store.CharactersStore`. Запись
в стор происходит только в :meth:`CharacterEditorModel.save`, при нажатии
«Сохранить» в диалоге. Закрытие диалога через «Отмена» отбрасывает
копию целиком.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from rpformatter.core.stores.characters_store import CharactersStore


class CharacterEditorModel(QObject):
    """Состояние редактора персонажа: гардероб, пресеты, текущий наряд.

    Модель не знает о виджетах. Вместо этого она эмитит три сигнала
    при изменении соответствующих секций:

    - :attr:`~CharacterEditorModel.wardrobe_changed` — менялся список
      гардероба.
    - :attr:`~CharacterEditorModel.presets_changed` — менялись пресеты
      (или их содержимое).
    - :attr:`~CharacterEditorModel.outfit_changed` — менялся текущий
      наряд.

    Одна операция может эмитить несколько сигналов одновременно:
    например, удаление предмета из гардероба чистит его из всех
    пресетов и наряда, поэтому приходят все три сигнала.

    Args:
        store: Стор персонажей, откуда берутся данные.
        prompt_key: Название сеттинга.
        character_name: Полное имя персонажа, которого редактируем.
        parent: Qt-родитель для управления временем жизни.
    """

    wardrobe_changed = Signal()
    presets_changed = Signal()
    outfit_changed = Signal()

    def __init__(
            self,
            store: CharactersStore,
            prompt_key: str,
            character_name: str,
            parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._prompt_key = prompt_key
        self._character_name = character_name
        self._details: dict = {}
        self._load()

    # ------------------------------ load / save

    def _load(self) -> None:
        """Загружает детали персонажа из стора в локальную копию.

        Копия делается в :meth:`_load`, чтобы правки не утекали в стор
        до явного :meth:`save`. Три обязательных ключа проставляются
        через ``setdefault``: если у персонажа ещё нет одежды, при
        первом редактировании структура будет корректной.
        """
        details = self._store.get_character_details(self._prompt_key, self._character_name)
        self._details = details.copy()
        self._details.setdefault("clothing_items", [])
        self._details.setdefault("clothing_presets", {})
        self._details.setdefault("current_outfit", [])

    def save(self) -> None:
        """Записывает изменения в стор.

        Передаёт только три поля обвеса. Метаданные (имя, дата, пол)
        не трогаются — они живут в лорбуке, а не в этом сторе. Стор,
        в свою очередь, эмитит
        :attr:`~rpformatter.core.stores.characters_store.CharactersStore.character_details_updated`,
        на который подписаны панели в главном окне.
        """
        self._store.update_character_details(
            self._prompt_key,
            self._character_name,
            {
                "clothing_items": self._details["clothing_items"],
                "clothing_presets": self._details["clothing_presets"],
                "current_outfit": self._details["current_outfit"],
            },
        )

    # ------------------------------ getters

    @property
    def clothing_items(self) -> list[dict]:
        """Полный список предметов гардероба.

        Возвращает ссылку на внутренний список, а не копию: виджеты
        только читают его для отображения, менять не должны.
        """
        return self._details["clothing_items"]

    @property
    def presets(self) -> dict[str, list[dict]]:
        """Карта «название пресета → список предметов»."""
        return self._details["clothing_presets"]

    @property
    def outfit(self) -> list[dict]:
        """Текущий наряд — список предметов в порядке добавления."""
        return self._details["current_outfit"]

    def item_at(self, row: int) -> dict | None:
        """Возвращает предмет гардероба по индексу.

        Безопасно к отрицательным и выходящим за границы индексам —
        возвращает ``None`` вместо исключения.

        Args:
            row: Индекс в :attr:`~CharacterEditorModel.clothing_items`.

        Returns:
            Словарь предмета или ``None``.
        """
        items = self._details["clothing_items"]
        return items[row] if 0 <= row < len(items) else None

    def preset_items(self, name: str) -> list[dict]:
        """Возвращает содержимое пресета по имени.

        Пустая строка и несуществующее имя одинаково возвращают
        пустой список — не нужно проверять отдельно.

        Args:
            name: Название пресета.

        Returns:
            Список предметов или пустой список.
        """
        return self._details["clothing_presets"].get(name, [])

    # ------------------------------ wardrobe

    def add_clothing_item(self, item: dict) -> bool:
        """Добавляет предмет в гардероб.

        Название обрезается и проверяется на уникальность среди
        существующих предметов. Это единственное место, где валидируется
        уникальность имён при добавлении.

        Args:
            item: Словарь предмета, обычно из
                :meth:`~rpformatter.features.characters.ui.dialogs.character_editor.item_editor_dialog.ItemEditorDialog.get_item`.

        Returns:
            ``True``, если предмет добавлен. ``False``, если имя пустое
            или уже занято.
        """
        name = item.get("name", "").strip()
        if not name or any(it.get("name") == name for it in self.clothing_items):
            return False
        self.clothing_items.append(item)
        self.wardrobe_changed.emit()
        return True

    def update_clothing_item(self, row: int, new_item: dict) -> bool:
        """Обновляет предмет гардероба и каскадно — все его копии.

        Предмет хранится в трёх местах: в гардеробе, в пресетах, где
        он использован, и в текущем наряде, если он туда добавлен.
        Все три места содержат разные копии одного словаря, поэтому
        после правки нужно синхронизировать их — иначе пользователь
        изменит название в гардеробе, а в наряде останется старое.

        Синхронизация ищет копии **по старому имени**: если пользователь
        переименовал предмет, копии в пресетах и наряде обновляются
        через ``dict.update`` — то есть подтягивают новое название.

        Args:
            row: Индекс предмета в :attr:`~CharacterEditorModel.clothing_items`.
            new_item: Обновлённые данные предмета. Имя внутри должно
                быть непустым и уникальным (кроме случая, когда оно
                совпадает с прежним именем того же предмета).

        Returns:
            ``True``, если обновление прошло. ``False``, если индекс
            невалиден, имя пустое или конфликтует с другим предметом.
        """
        old_item = self.item_at(row)
        if old_item is None:
            return False
        new_name = new_item.get("name", "").strip()
        if not new_name:
            return False
        old_name = old_item.get("name", "")
        if new_name != old_name and any(
                it.get("name") == new_name for it in self.clothing_items if it is not old_item
        ):
            return False

        self.clothing_items[row] = new_item

        # Каскадное обновление: пресеты и наряд
        for preset_items in self.presets.values():
            for it in preset_items:
                if it.get("name") == old_name:
                    it.update(new_item)
        for it in self.outfit:
            if it.get("name") == old_name:
                it.update(new_item)

        self.wardrobe_changed.emit()
        self.presets_changed.emit()
        self.outfit_changed.emit()
        return True

    def delete_clothing_item(self, row: int) -> None:
        """Удаляет предмет из гардероба и каскадно — из пресетов и наряда.

        Удаление по имени, а не по ссылке: в пресетах и наряде лежат
        копии словаря, но имя у них то же. Если у нескольких предметов
        одинаковое имя (что в теории невозможно после валидации, но
        возможно в старых данных) — удалятся все.

        Args:
            row: Индекс предмета в :attr:`~CharacterEditorModel.clothing_items`.
                Если вне границ — метод ничего не делает.
        """
        item = self.item_at(row)
        if item is None:
            return
        name = item.get("name", "")
        del self.clothing_items[row]

        for preset_items in self.presets.values():
            preset_items[:] = [it for it in preset_items if it.get("name") != name]
        self.outfit[:] = [it for it in self.outfit if it.get("name") != name]

        self.wardrobe_changed.emit()
        self.presets_changed.emit()
        self.outfit_changed.emit()

    # ------------------------------ presets

    def add_preset(self, name: str) -> bool:
        """Создаёт новый пустой пресет.

        Args:
            name: Название. Пробелы по краям обрезаются.

        Returns:
            ``True``, если пресет создан. ``False``, если имя пустое
            или такой пресет уже существует.
        """
        name = name.strip()
        if not name or name in self.presets:
            return False
        self.presets[name] = []
        self.presets_changed.emit()
        return True

    def delete_preset(self, name: str) -> None:
        """Удаляет пресет по имени.

        Предметы, которые были в пресете, остаются в гардеробе — пресет
        не связан с ними жёстко, только хранит копии.

        Args:
            name: Название пресета. Несуществующие имена игнорируются.
        """
        if name in self.presets:
            del self.presets[name]
            self.presets_changed.emit()

    def add_item_to_preset(self, preset_name: str, wardrobe_row: int) -> bool:
        """Копирует предмет из гардероба в пресет.

        В пресет добавляется **копия** словаря, а не ссылка на оригинал:
        дальнейшие правки гардероба не должны автоматически менять
        содержимое пресета. Но при обновлении предмета через
        :meth:`update_clothing_item` каскадная синхронизация всё равно
        подтянет новые поля.

        Args:
            preset_name: Название пресета.
            wardrobe_row: Индекс предмета в
                :attr:`~CharacterEditorModel.clothing_items`.

        Returns:
            ``True``, если предмет добавлен.
        """
        if preset_name not in self.presets:
            return False
        item = self.item_at(wardrobe_row)
        if item is None:
            return False
        self.presets[preset_name].append(dict(item))
        self.presets_changed.emit()
        return True

    def remove_item_from_preset(self, preset_name: str, index: int) -> None:
        """Удаляет предмет из пресета по индексу.

        Индекс — позиция в исходном списке пресета, не визуальная
        строка. Панель пресетов хранит мапинг и передаёт именно
        исходный индекс.

        Args:
            preset_name: Название пресета.
            index: Индекс предмета внутри пресета.
        """
        items = self.presets.get(preset_name)
        if not items or not (0 <= index < len(items)):
            return
        del items[index]
        self.presets_changed.emit()

    def apply_preset_to_outfit(self, preset_name: str) -> bool:
        """Заменяет текущий наряд содержимым пресета.

        Прежний наряд полностью отбрасывается — операция не дополняет,
        а замещает. Все предметы копируются: дальнейшие правки в
        пресете не должны менять уже применённый наряд.

        Args:
            preset_name: Название пресета.

        Returns:
            ``True``, если наряд заменён.
        """
        if preset_name not in self.presets:
            return False
        self._details["current_outfit"] = [dict(x) for x in self.presets[preset_name]]
        self.outfit_changed.emit()
        return True

    # ------------------------------ outfit

    def add_item_to_outfit(self, wardrobe_row: int) -> bool:
        """Добавляет предмет из гардероба в текущий наряд.

        Как и :meth:`add_item_to_preset`, добавляется копия словаря,
        чтобы правки гардероба не меняли наряд автоматически.

        Args:
            wardrobe_row: Индекс предмета в
                :attr:`~CharacterEditorModel.clothing_items`.

        Returns:
            ``True``, если предмет добавлен.
        """
        item = self.item_at(wardrobe_row)
        if item is None:
            return False
        self.outfit.append(dict(item))
        self.outfit_changed.emit()
        return True

    def remove_item_from_outfit(self, index: int) -> None:
        """Удаляет предмет из наряда по индексу.

        Индекс — позиция в исходном списке наряда, не визуальная
        строка. Панель наряда хранит мапинг и передаёт именно
        исходный индекс.

        Args:
            index: Индекс в :attr:`~CharacterEditorModel.outfit`.
        """
        if 0 <= index < len(self.outfit):
            del self.outfit[index]
            self.outfit_changed.emit()

    def clear_outfit(self) -> None:
        """Удаляет все предметы из текущего наряда.

        Пресеты и гардероб не трогаются.
        """
        self.outfit.clear()
        self.outfit_changed.emit()
