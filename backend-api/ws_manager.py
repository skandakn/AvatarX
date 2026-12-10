"""WebSocket connection manager for real-time Driver HUD and Admin alerts."""

from __future__ import annotations

import logging
from typing import Any, Dict, Set

from fastapi import WebSocket

LOGGER = logging.getLogger("backend_api.ws")


class AlertConnectionManager:
    """Maintains active `/ws/alerts` clients and broadcasts JSON alert events."""

    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()

    @property
    def active_count(self) -> int:
        return len(self._connections)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)
        LOGGER.info("WebSocket client connected (active=%d)", len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)
        LOGGER.info("WebSocket client disconnected (active=%d)", len(self._connections))

    async def broadcast(self, payload: Dict[str, Any]) -> None:
        """Broadcast JSON payload to all connected WebSocket clients, pruning dead sockets."""
        if not self._connections:
            return
        stale: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception as exc:
                LOGGER.debug("Pruning stale WebSocket client: %s", exc)
                stale.append(ws)
        for ws in stale:
            self._connections.discard(ws)
