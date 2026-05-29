from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class Depends:
    """Declare a dependency for endpoint parameters.

    Example:
        def get_settings():
            return {"env": "dev"}

        @app.get("/info")
        async def info(settings = Depends(get_settings)):
            return settings
    """

    dependency: Callable[..., Any]
    use_cache: bool = True


class DependencyResolutionError(Exception):
    """Raised when a dependency cannot be resolved."""
