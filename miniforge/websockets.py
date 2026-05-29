from __future__ import annotations

import json
from typing import Any


class WebSocketDisconnect(Exception):
    def __init__(self, code: int = 1000, reason: str | None = None) -> None:
        self.code = code
        self.reason = reason or ""
        super().__init__(f"WebSocket disconnected with code {code}")


class WebSocket:
    """Small ASGI WebSocket wrapper.

    It exposes the core operations needed by websocket endpoints while keeping
    the underlying ASGI receive/send channel visible enough to learn from.
    """

    def __init__(self, scope: dict, receive: Any, send: Any, path_params: dict[str, Any] | None = None) -> None:
        self.scope = scope
        self._receive = receive
        self._send = send
        self.path_params = path_params or {}
        self.accepted = False
        self._connect_received = False
        self.app: Any = None

    @property
    def path(self) -> str:
        return self.scope.get("path", "")

    @property
    def headers(self) -> list[tuple[bytes, bytes]]:
        return self.scope.get("headers", [])

    @property
    def query_string(self) -> bytes:
        return self.scope.get("query_string", b"")

    async def accept(self, subprotocol: str | None = None, headers: list[tuple[bytes, bytes]] | None = None) -> None:
        await self._ensure_connected()
        message: dict[str, Any] = {"type": "websocket.accept"}
        if subprotocol is not None:
            message["subprotocol"] = subprotocol
        if headers is not None:
            message["headers"] = headers
        await self._send(message)
        self.accepted = True

    async def close(self, code: int = 1000, reason: str = "") -> None:
        await self._send({"type": "websocket.close", "code": code, "reason": reason})

    async def _ensure_connected(self) -> None:
        if self._connect_received:
            return
        message = await self._receive()
        if message.get("type") == "websocket.connect":
            self._connect_received = True
            return
        if message.get("type") == "websocket.disconnect":
            raise WebSocketDisconnect(message.get("code", 1000), message.get("reason", ""))
        # Some tests/servers may begin with receive messages; keep it for normal receive.
        self._connect_received = True
        self._pending_message = message

    async def receive(self) -> dict[str, Any]:
        if hasattr(self, "_pending_message"):
            message = self._pending_message
            del self._pending_message
        else:
            await self._ensure_connected()
            message = await self._receive()
        if message.get("type") == "websocket.disconnect":
            raise WebSocketDisconnect(message.get("code", 1000), message.get("reason", ""))
        if message.get("type") == "websocket.connect":
            return await self.receive()
        return message

    async def receive_text(self) -> str:
        message = await self.receive()
        if "text" in message and message["text"] is not None:
            return message["text"]
        if "bytes" in message and message["bytes"] is not None:
            return message["bytes"].decode("utf-8")
        return ""

    async def receive_bytes(self) -> bytes:
        message = await self.receive()
        if "bytes" in message and message["bytes"] is not None:
            return message["bytes"]
        if "text" in message and message["text"] is not None:
            return message["text"].encode("utf-8")
        return b""

    async def receive_json(self) -> Any:
        return json.loads(await self.receive_text())

    async def send_text(self, text: str) -> None:
        await self._send({"type": "websocket.send", "text": text})

    async def send_bytes(self, data: bytes) -> None:
        await self._send({"type": "websocket.send", "bytes": data})

    async def send_json(self, data: Any) -> None:
        await self.send_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False))
