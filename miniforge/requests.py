from __future__ import annotations

import json
from collections.abc import Mapping
from urllib.parse import parse_qsl
from typing import Any


class Headers(Mapping[str, str]):
    def __init__(self, raw: list[tuple[bytes, bytes]] | None = None) -> None:
        self._data = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in (raw or [])
        }

    def __getitem__(self, key: str) -> str:
        return self._data[key.lower()]

    def __iter__(self):
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key.lower(), default)


class QueryParams(Mapping[str, str]):
    def __init__(self, query_string: bytes | str = b"") -> None:
        if isinstance(query_string, bytes):
            query_string = query_string.decode("latin-1")
        self._pairs = parse_qsl(query_string, keep_blank_values=True)
        self._data = dict(self._pairs)

    def __getitem__(self, key: str) -> str:
        return self._data[key]

    def __iter__(self):
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def getlist(self, key: str) -> list[str]:
        return [value for k, value in self._pairs if k == key]

    def getall(self, key: str) -> list[str]:
        return self.getlist(key)


class Request:
    def __init__(self, scope: dict, receive: Any, path_params: dict[str, str] | None = None) -> None:
        self.scope = scope
        self._receive = receive
        self.path_params = path_params or {}
        self._body: bytes | None = None
        self.state: dict[str, Any] = {}

    @property
    def method(self) -> str:
        return self.scope.get("method", "").upper()

    @property
    def path(self) -> str:
        return self.scope.get("path", "")

    @property
    def headers(self) -> Headers:
        return Headers(self.scope.get("headers", []))

    @property
    def query_params(self) -> QueryParams:
        return QueryParams(self.scope.get("query_string", b""))

    async def body(self) -> bytes:
        if self._body is not None:
            return self._body

        chunks: list[bytes] = []
        more_body = True
        while more_body:
            message = await self._receive()
            if message["type"] != "http.request":
                continue
            chunks.append(message.get("body", b""))
            more_body = message.get("more_body", False)

        self._body = b"".join(chunks)
        return self._body

    async def json(self) -> Any:
        raw = await self.body()
        if not raw:
            return None
        return json.loads(raw.decode("utf-8"))
