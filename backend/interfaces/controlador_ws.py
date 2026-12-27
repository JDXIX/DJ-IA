"""Capa Interfaces: WebSocket en vivo (/ws/session a 10 Hz) e IEventPublisherPort."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.application.puertos import IEventPublisherPort

logger = logging.getLogger("dj_ia.ws")


class CentroWebSocket(IEventPublisherPort):
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def conectar(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.add(ws)

    def desconectar(self, ws: WebSocket) -> None:
        self._connections.discard(ws)

    async def broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        if not self._connections:
            return
        message = json.dumps({"event": event_type, "data": payload}, ensure_ascii=False)
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)

    def publicar(self, event_type: str, payload: dict[str, Any]) -> None:
        if self._loop is None or not self._loop.is_running():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(event_type, payload), self._loop)
        except Exception as exc:
            logger.debug("No se pudo publicar evento WS %s: %s", event_type, exc)


def create_ws_router(hub: CentroWebSocket, get_state_fn: Callable[[], Optional[dict[str, Any]]]) -> APIRouter:
    router = APIRouter()

    @router.websocket("/ws/session")
    async def session_ws(ws: WebSocket) -> None:
        hub.bind_loop(asyncio.get_running_loop())
        await hub.conectar(ws)
        try:
            # Emitir estado en vivo a 10 Hz mientras el cliente esté conectado
            while True:
                state = get_state_fn()
                await ws.send_text(
                    json.dumps({"event": "tick", "data": state}, ensure_ascii=False)
                )
                await asyncio.sleep(0.1)
        except WebSocketDisconnect:
            hub.desconectar(ws)
        except Exception:
            hub.desconectar(ws)

    return router
