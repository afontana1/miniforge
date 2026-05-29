from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class BackgroundTask:
    """A single callable to run after the response body has been sent."""

    func: Callable[..., Any]
    args: tuple[Any, ...] = ()
    kwargs: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.args, tuple):
            self.args = (self.args,)

    async def __call__(self) -> None:
        result = self.func(*self.args, **(self.kwargs or {}))
        if inspect.isawaitable(result):
            await result


class BackgroundTasks:
    """A small ordered collection of background work.

    Tasks are executed sequentially after the HTTP response is sent. This is
    intended for lightweight follow-up work such as logging, cache invalidation,
    or enqueueing jobs in another system. Long-running CPU work should be moved
    to a real worker process or queue.
    """

    def __init__(self, tasks: list[BackgroundTask] | None = None) -> None:
        self.tasks = tasks or []

    def add_task(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        self.tasks.append(BackgroundTask(func, args, kwargs))

    def extend(self, other: "BackgroundTasks") -> None:
        self.tasks.extend(other.tasks)

    def __bool__(self) -> bool:
        return bool(self.tasks)

    async def __call__(self) -> None:
        for task in self.tasks:
            await task()
