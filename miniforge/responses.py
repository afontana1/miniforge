from __future__ import annotations

import json
from typing import Any

from .background import BackgroundTask, BackgroundTasks
from .serialization import jsonable_encoder

HeaderList = list[tuple[bytes, bytes]]


class Response:
    """Base ASGI response object.

    A Response is itself a tiny ASGI app: it can be awaited with
    (scope, receive, send) and will emit ASGI response messages.
    """

    media_type = "text/plain; charset=utf-8"

    def __init__(
        self,
        content: bytes | str = b"",
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | BackgroundTasks | None = None,
    ) -> None:
        self.status_code = status_code
        self.media_type = media_type or self.media_type
        self.background = background
        self.body = self.render(content)
        self.headers = self.init_headers(headers)

    def render(self, content: bytes | str) -> bytes:
        if isinstance(content, bytes):
            return content
        return content.encode("utf-8")

    def init_headers(self, headers: dict[str, str] | None = None) -> HeaderList:
        raw_headers: HeaderList = []
        provided = {k.lower(): v for k, v in (headers or {}).items()}

        if "content-length" not in provided:
            raw_headers.append((b"content-length", str(len(self.body)).encode("latin-1")))
        if "content-type" not in provided and self.media_type:
            raw_headers.append((b"content-type", self.media_type.encode("latin-1")))

        for key, value in provided.items():
            raw_headers.append((key.encode("latin-1"), value.encode("latin-1")))

        return raw_headers

    def set_header(self, key: str, value: str) -> None:
        lower = key.lower().encode("latin-1")
        raw_value = value.encode("latin-1")
        self.headers = [(k, v) for k, v in self.headers if k.lower() != lower]
        self.headers.append((lower, raw_value))

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        await send({
            "type": "http.response.start",
            "status": self.status_code,
            "headers": self.headers,
        })
        await send({
            "type": "http.response.body",
            "body": self.body,
        })
        if self.background is not None:
            await self.background()


class JSONResponse(Response):
    media_type = "application/json"

    def __init__(
        self,
        content: Any,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        background: BackgroundTask | BackgroundTasks | None = None,
    ) -> None:
        self.content = content
        super().__init__(content=b"", status_code=status_code, headers=headers, background=background)

    def render(self, content: Any) -> bytes:
        return json.dumps(jsonable_encoder(self.content), separators=(",", ":"), ensure_ascii=False).encode("utf-8")


class TextResponse(Response):
    media_type = "text/plain; charset=utf-8"


class HTMLResponse(Response):
    media_type = "text/html; charset=utf-8"


class RedirectResponse(Response):
    def __init__(self, url: str, status_code: int = 307, headers: dict[str, str] | None = None, background: BackgroundTask | BackgroundTasks | None = None) -> None:
        merged = {**(headers or {}), "location": url}
        super().__init__(content=b"", status_code=status_code, headers=merged, background=background)


def response_from_result(result: Any) -> Response:
    """Convert common Python return values into Response objects."""
    if isinstance(result, Response):
        return result
    if isinstance(result, bytes):
        return Response(result)
    if isinstance(result, str):
        return TextResponse(result)
    return JSONResponse(result)
