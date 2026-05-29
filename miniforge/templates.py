from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from .responses import HTMLResponse

_VAR_PATTERN = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")


class Templates:
    """Tiny template loader with {{ variable }} interpolation.

    This is intentionally not a Jinja clone. It is a zero-dependency teaching
    layer that can be swapped out later for a real templating backend.
    """

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory).resolve()
        if not self.directory.exists() or not self.directory.is_dir():
            raise RuntimeError(f"Template directory does not exist: {self.directory}")

    def render(self, name: str, context: dict[str, Any] | None = None) -> str:
        path = (self.directory / name).resolve()
        if self.directory not in path.parents and path != self.directory:
            raise RuntimeError("Template path escapes configured directory")
        source = path.read_text(encoding="utf-8")
        values = context or {}

        def replace(match: re.Match[str]) -> str:
            key = match.group(1)
            value = values.get(key, "")
            return html.escape(str(value))

        return _VAR_PATTERN.sub(replace, source)

    def response(self, name: str, context: dict[str, Any] | None = None, *, status_code: int = 200) -> HTMLResponse:
        return HTMLResponse(self.render(name, context), status_code=status_code)


class TemplateResponse(HTMLResponse):
    def __init__(self, templates: Templates, name: str, context: dict[str, Any] | None = None, *, status_code: int = 200) -> None:
        super().__init__(templates.render(name, context), status_code=status_code)
