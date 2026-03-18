from __future__ import annotations

from typing import Dict

from fastapi import WebSocket


class WebSocketManager:
    def __init__(self) -> None:
        self.connections: Dict[str, WebSocket] = {}

    async def connect(self, task_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections[task_id] = websocket

    async def send_update(self, task_id: str, data: dict) -> None:
        ws = self.connections.get(task_id)
        if ws:
            await ws.send_json(data)

    def disconnect(self, task_id: str) -> None:
        self.connections.pop(task_id, None)


ws_manager = WebSocketManager()

