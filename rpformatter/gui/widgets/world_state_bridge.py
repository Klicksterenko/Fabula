from PySide6.QtCore import QObject, Signal, Slot


class WorldStateBridge(QObject):
    worldStateReceived = Signal(str)  # metaContent из JS

    @Slot(str)
    def postMessage(self, payload_json: str):
        # JS присылает JSON-строку или dict — зависит от того, как ты это отправишь
        import json
        try:
            data = json.loads(payload_json) if isinstance(payload_json, str) else payload_json
        except Exception:
            return
        if data.get("type") == "worldStateUpdate":
            self.worldStateReceived.emit(data.get("content", ""))
