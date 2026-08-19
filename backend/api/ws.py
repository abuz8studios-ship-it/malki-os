"""WebSocket event bus — multiplexed real-time events."""
from __future__ import annotations
import asyncio
import json
from typing import Set
from fastapi import WebSocket, WebSocketDisconnect


class EventBus:
    def __init__(self):
        self.clients: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self.clients.add(ws)
        await ws.send_json({"type": "system.health", "payload": {"connected": True}})

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            self.clients.discard(ws)

    async def broadcast(self, event: dict):
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for d in dead:
                    self.clients.discard(d)


BUS = EventBus()
