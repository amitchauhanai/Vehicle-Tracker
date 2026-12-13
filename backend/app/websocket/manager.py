import asyncio
import logging
from typing import Any, Dict, Set

from fastapi import WebSocket

logger = logging.getLogger("vehicle_tracking.websocket")


class ConnectionManager:
    """Keeps track of connected dashboards and sends messages to all of them."""

    def __init__(self, send_timeout: float = 5.0):
        self._connections: Set[WebSocket] = set()
        self.send_timeout = send_timeout  # a client that cannot receive within this time is dropped

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)  # safe even if it is already gone

    async def _send(self, websocket: WebSocket, message: Dict[str, Any]) -> bool:
        try:
            await asyncio.wait_for(websocket.send_json(message), timeout=self.send_timeout)
            return True
        except Exception:  # closed, broken or too slow
            return False

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Send one message to every client. One bad client never stops the others."""
        clients = list(self._connections)  # copy: the set may change while we send
        if not clients:
            return
        results = await asyncio.gather(*(self._send(ws, message) for ws in clients))
        for websocket, delivered in zip(clients, results):
            if not delivered:
                self.disconnect(websocket)
                logger.info("Dropped a WebSocket client that could not receive (%d left)",
                            self.connection_count)


# One shared manager for the whole application
manager = ConnectionManager()