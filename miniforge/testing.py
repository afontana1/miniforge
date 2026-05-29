from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode, urlsplit


@dataclass
class ClientResponse:
    status_code: int
    headers: dict[str, str]
    content: bytes

    @property
    def text(self) -> str:
        charset = "utf-8"
        content_type = self.headers.get("content-type", "")
        if "charset=" in content_type:
            charset = content_type.split("charset=", 1)[1].split(";", 1)[0].strip()
        return self.content.decode(charset)

    def json(self) -> Any:
        return json.loads(self.content.decode("utf-8"))


class AsyncTestClient:
    __test__ = False

    """Small in-process ASGI test client.

    It calls the app directly with ASGI scopes, so no socket, port, or Uvicorn
    process is needed for tests.
    """

    def __init__(self, app: Any, server: tuple[str, int] = ("testserver", 80)) -> None:
        self.app = app
        self.server = server

    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        content: bytes | str | None = None,
        json_body: Any = None,
    ) -> ClientResponse:
        parsed = urlsplit(url)
        path = parsed.path or "/"
        query_string = parsed.query.encode("latin-1")
        raw_headers = [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in (headers or {}).items()]

        if json_body is not None:
            body = json.dumps(json_body).encode("utf-8")
            if not any(k == b"content-type" for k, _ in raw_headers):
                raw_headers.append((b"content-type", b"application/json"))
        elif isinstance(content, str):
            body = content.encode("utf-8")
        else:
            body = content or b""

        if not any(k == b"content-length" for k, _ in raw_headers):
            raw_headers.append((b"content-length", str(len(body)).encode("latin-1")))

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": parsed.scheme or "http",
            "path": path,
            "raw_path": path.encode("latin-1"),
            "query_string": query_string,
            "headers": raw_headers,
            "client": ("testclient", 50000),
            "server": self.server,
        }

        request_sent = False
        sent_messages: list[dict[str, Any]] = []

        async def receive() -> dict[str, Any]:
            nonlocal request_sent
            if not request_sent:
                request_sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message: dict[str, Any]) -> None:
            sent_messages.append(message)

        await self.app(scope, receive, send)

        status = 500
        response_headers: dict[str, str] = {}
        chunks: list[bytes] = []
        for message in sent_messages:
            if message["type"] == "http.response.start":
                status = message["status"]
                response_headers = {
                    key.decode("latin-1").lower(): value.decode("latin-1")
                    for key, value in message.get("headers", [])
                }
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))
        return ClientResponse(status, response_headers, b"".join(chunks))

    async def get(self, url: str, **kwargs: Any) -> ClientResponse:
        return await self.request("GET", url, **kwargs)

    async def post(self, url: str, **kwargs: Any) -> ClientResponse:
        return await self.request("POST", url, **kwargs)

    async def put(self, url: str, **kwargs: Any) -> ClientResponse:
        return await self.request("PUT", url, **kwargs)

    async def patch(self, url: str, **kwargs: Any) -> ClientResponse:
        return await self.request("PATCH", url, **kwargs)

    async def delete(self, url: str, **kwargs: Any) -> ClientResponse:
        return await self.request("DELETE", url, **kwargs)

    def websocket_connect(self, path: str) -> "WebSocketTestSession":
        return WebSocketTestSession(self.app, path, self.server)


class TestClient:
    """Synchronous convenience wrapper around AsyncTestClient for HTTP tests."""

    __test__ = False

    def __init__(self, app: Any, server: tuple[str, int] = ("testserver", 80)) -> None:
        self._async = AsyncTestClient(app, server=server)

    def request(self, method: str, url: str, **kwargs: Any) -> ClientResponse:
        return asyncio.run(self._async.request(method, url, **kwargs))

    def get(self, url: str, **kwargs: Any) -> ClientResponse:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> ClientResponse:
        return self.request("POST", url, **kwargs)

    def put(self, url: str, **kwargs: Any) -> ClientResponse:
        return self.request("PUT", url, **kwargs)

    def patch(self, url: str, **kwargs: Any) -> ClientResponse:
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> ClientResponse:
        return self.request("DELETE", url, **kwargs)


class WebSocketTestSession:
    __test__ = False

    def __init__(self, app: Any, path: str, server: tuple[str, int]) -> None:
        self.app = app
        self.path = path
        self.server = server
        self._incoming: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._outgoing: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._task: asyncio.Task[Any] | None = None
        self.accepted = False

    async def __aenter__(self) -> "WebSocketTestSession":
        await self.connect()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()

    async def connect(self) -> None:
        parsed = urlsplit(self.path)
        path = parsed.path or "/"
        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "scheme": "ws",
            "path": path,
            "raw_path": path.encode("latin-1"),
            "query_string": parsed.query.encode("latin-1"),
            "headers": [],
            "client": ("testclient", 50000),
            "server": self.server,
            "subprotocols": [],
        }

        await self._incoming.put({"type": "websocket.connect"})

        async def receive() -> dict[str, Any]:
            return await self._incoming.get()

        async def send(message: dict[str, Any]) -> None:
            await self._outgoing.put(message)

        self._task = asyncio.create_task(self.app(scope, receive, send))
        message = await self._outgoing.get()
        if message["type"] == "websocket.accept":
            self.accepted = True
            return
        if message["type"] == "websocket.close":
            raise RuntimeError(f"WebSocket rejected: {message.get('code')} {message.get('reason', '')}")
        raise RuntimeError(f"Unexpected WebSocket message: {message!r}")

    async def send_text(self, text: str) -> None:
        await self._incoming.put({"type": "websocket.receive", "text": text})

    async def send_json(self, data: Any) -> None:
        await self.send_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False))

    async def receive(self) -> dict[str, Any]:
        message = await self._outgoing.get()
        if message["type"] == "websocket.close":
            raise RuntimeError(f"WebSocket closed: {message.get('code')} {message.get('reason', '')}")
        return message

    async def receive_text(self) -> str:
        message = await self.receive()
        return message.get("text") or message.get("bytes", b"").decode("utf-8")

    async def receive_json(self) -> Any:
        return json.loads(await self.receive_text())

    async def close(self, code: int = 1000, reason: str = "") -> None:
        if self._task is None:
            return
        await self._incoming.put({"type": "websocket.disconnect", "code": code, "reason": reason})
        try:
            await asyncio.wait_for(self._task, timeout=1)
        except asyncio.TimeoutError:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
