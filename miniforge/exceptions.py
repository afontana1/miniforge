from __future__ import annotations

from typing import Any


class HTTPException(Exception):
    """Exception that maps directly to an HTTP response."""

    def __init__(self, status_code: int, detail: Any = None, headers: dict[str, str] | None = None) -> None:
        self.status_code = status_code
        self.detail = detail if detail is not None else self.default_detail(status_code)
        self.headers = headers or {}
        super().__init__(str(self.detail))

    @staticmethod
    def default_detail(status_code: int) -> str:
        defaults = {
            400: "Bad Request",
            401: "Unauthorized",
            403: "Forbidden",
            404: "Not Found",
            405: "Method Not Allowed",
            422: "Unprocessable Entity",
            500: "Internal Server Error",
        }
        return defaults.get(status_code, "HTTP Error")
