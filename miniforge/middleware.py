from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Awaitable, Callable, Protocol

from .requests import Request
from .responses import Response


class CallNext(Protocol):
    def __call__(self, request: Request) -> Awaitable[Response]: ...


MiddlewareCallable = Callable[[Request, CallNext], Awaitable[Response]]


@dataclass
class Middleware:
    func: MiddlewareCallable


async def timing_middleware(request: Request, call_next: CallNext) -> Response:
    """Example middleware: adds x-process-time-ms to every response."""
    start = perf_counter()
    response = await call_next(request)
    elapsed_ms = (perf_counter() - start) * 1000
    response.set_header("x-process-time-ms", f"{elapsed_ms:.3f}")
    return response
