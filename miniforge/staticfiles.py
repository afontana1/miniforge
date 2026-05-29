from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .responses import Response


class StaticFiles:
    """Small ASGI app for serving files from a directory.

    Intended to be mounted:
        app.mount('/static', StaticFiles(directory='static'))
    """

    def __init__(self, directory: str | Path, *, html: bool = False) -> None:
        self.directory = Path(directory).resolve()
        self.html = html
        if not self.directory.exists() or not self.directory.is_dir():
            raise RuntimeError(f"Static directory does not exist: {self.directory}")

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await Response("Unsupported scope type", status_code=500)(scope, receive, send)
            return
        if scope.get("method", "GET").upper() not in {"GET", "HEAD"}:
            await Response("Method Not Allowed", status_code=405, headers={"allow": "GET, HEAD"})(scope, receive, send)
            return

        requested = unquote(scope.get("path", "/")).lstrip("/")
        file_path = (self.directory / requested).resolve()

        # Prevent path traversal outside the static directory.
        if self.directory not in file_path.parents and file_path != self.directory:
            await Response("Not Found", status_code=404)(scope, receive, send)
            return

        if file_path.is_dir() and self.html:
            file_path = file_path / "index.html"

        if not file_path.exists() or not file_path.is_file():
            await Response("Not Found", status_code=404)(scope, receive, send)
            return

        content = file_path.read_bytes()
        media_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        if scope.get("method", "GET").upper() == "HEAD":
            content = b""
        await Response(content, media_type=media_type)(scope, receive, send)
