from __future__ import annotations

import json

from PySide6.QtCore import QObject, Signal, Slot


class WorldStateBridge(QObject):
    """Мост JS → Python для приёма обновлений meta-блока.

    JS вызывает ``pythonBridge.postMessage(jsonString)`` со строкой вида:
        {"type": "worldStateUpdate", "content": "<meta content>"}
    """

    worldStateReceived = Signal(str)

    @Slot(str)
    def postMessage(self, payload_json: str) -> None:
        try:
            data = json.loads(payload_json)
        except (TypeError, ValueError):
            return

        if not isinstance(data, dict):
            return
        if data.get("type") != "worldStateUpdate":
            return

        self.worldStateReceived.emit(data.get("content", ""))