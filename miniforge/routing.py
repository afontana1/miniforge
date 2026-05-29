from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Pattern
from uuid import UUID

PathParams = dict[str, Any]
Endpoint = Callable[..., Any]

CONVERTER_PATTERNS: dict[str, str] = {
    "str": r"[^/]+",
    "int": r"-?\d+",
    "float": r"-?(?:\d+(?:\.\d*)?|\.\d+)",
    "uuid": r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
    "path": r".*",
}

CONVERTERS = {
    "str": str,
    "int": int,
    "float": float,
    "uuid": UUID,
    "path": str,
}


@dataclass(frozen=True)
class PathParamSpec:
    name: str
    converter: str = "str"


def compile_path(path: str) -> tuple[Pattern[str], list[str], dict[str, str], int]:
    """Compile paths like /users/{id:int} or /files/{rest:path}."""
    param_names: list[str] = []
    converters: dict[str, str] = {}
    static_score = 0
    pattern = ""

    for part in re.split(r"(\{[^/{}]+\})", path):
        if not part:
            continue
        if part.startswith("{") and part.endswith("}"):
            inner = part[1:-1]
            if ":" in inner:
                name, converter = inner.split(":", 1)
            else:
                name, converter = inner, "str"
            if not name.isidentifier():
                raise ValueError(f"Invalid path parameter name {name!r} in {path!r}")
            if converter not in CONVERTER_PATTERNS:
                raise ValueError(f"Unknown path converter {converter!r} in {path!r}")
            param_names.append(name)
            converters[name] = converter
            pattern += rf"(?P<{name}>{CONVERTER_PATTERNS[converter]})"
        else:
            static_score += len(part)
            pattern += re.escape(part)

    return re.compile(rf"^{pattern}$"), param_names, converters, static_score


@dataclass
class WebSocketRouteMatch:
    route: "WebSocketRoute"
    path_params: PathParams


@dataclass
class RouteMatch:
    route: "Route"
    path_params: PathParams


@dataclass
class Route:
    method: str
    path: str
    endpoint: Endpoint
    name: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.method = self.method.upper()
        self.name = self.name or getattr(self.endpoint, "__name__", None)
        self.path_regex, self.param_names, self.param_converters, self.static_score = compile_path(self.path)

    @property
    def priority(self) -> tuple[int, int]:
        # Prefer more static routes and fewer params, so /users/me beats /users/{id}.
        return (self.static_score, -len(self.param_names))

    def matches(self, method: str, path: str) -> RouteMatch | None:
        if method.upper() != self.method:
            return None
        match = self.path_regex.match(path)
        if not match:
            return None
        raw_params = match.groupdict()
        path_params: dict[str, Any] = {}
        for name, raw_value in raw_params.items():
            converter = self.param_converters.get(name, "str")
            path_params[name] = CONVERTERS[converter](raw_value)
        return RouteMatch(route=self, path_params=path_params)


@dataclass
class WebSocketRoute:
    path: str
    endpoint: Endpoint
    name: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.name = self.name or getattr(self.endpoint, "__name__", None)
        self.path_regex, self.param_names, self.param_converters, self.static_score = compile_path(self.path)

    @property
    def priority(self) -> tuple[int, int]:
        return (self.static_score, -len(self.param_names))

    def matches(self, path: str) -> WebSocketRouteMatch | None:
        match = self.path_regex.match(path)
        if not match:
            return None
        raw_params = match.groupdict()
        path_params: dict[str, Any] = {}
        for name, raw_value in raw_params.items():
            converter = self.param_converters.get(name, "str")
            path_params[name] = CONVERTERS[converter](raw_value)
        return WebSocketRouteMatch(route=self, path_params=path_params)


class Router:
    def __init__(self, prefix: str = "") -> None:
        self.prefix = prefix.rstrip("/") if prefix != "/" else ""
        self.routes: list[Route] = []
        self.websocket_routes: list[WebSocketRoute] = []
        self._route_cache: dict[tuple[str, str], RouteMatch | None] = {}
        self._websocket_route_cache: dict[str, WebSocketRouteMatch | None] = {}

    def add_route(self, method: str, path: str, endpoint: Endpoint, **metadata: Any) -> Route:
        full_path = self._join_paths(self.prefix, path)
        route = Route(method=method, path=full_path, endpoint=endpoint, metadata=metadata)
        self.routes.append(route)
        self.routes.sort(key=lambda route: route.priority, reverse=True)
        self._route_cache.clear()
        return route

    def websocket(self, path: str, **metadata: Any):
        def decorator(func: Endpoint) -> Endpoint:
            full_path = self._join_paths(self.prefix, path)
            route = WebSocketRoute(path=full_path, endpoint=func, metadata=metadata)
            self.websocket_routes.append(route)
            self.websocket_routes.sort(key=lambda route: route.priority, reverse=True)
            self._websocket_route_cache.clear()
            return func
        return decorator

    def route(self, method: str, path: str, **metadata: Any):
        def decorator(func: Endpoint) -> Endpoint:
            self.add_route(method, path, func, **metadata)
            return func
        return decorator

    def get(self, path: str, **metadata: Any):
        return self.route("GET", path, **metadata)

    def post(self, path: str, **metadata: Any):
        return self.route("POST", path, **metadata)

    def put(self, path: str, **metadata: Any):
        return self.route("PUT", path, **metadata)

    def patch(self, path: str, **metadata: Any):
        return self.route("PATCH", path, **metadata)

    def delete(self, path: str, **metadata: Any):
        return self.route("DELETE", path, **metadata)

    def include_router(self, router: "Router", prefix: str = "") -> None:
        for route in router.routes:
            new_path = self._join_paths(prefix, route.path)
            self.routes.append(Route(route.method, new_path, route.endpoint, route.name, dict(route.metadata)))
        for route in router.websocket_routes:
            new_path = self._join_paths(prefix, route.path)
            self.websocket_routes.append(WebSocketRoute(new_path, route.endpoint, route.name, dict(route.metadata)))
        self.routes.sort(key=lambda route: route.priority, reverse=True)
        self.websocket_routes.sort(key=lambda route: route.priority, reverse=True)
        self._route_cache.clear()
        self._websocket_route_cache.clear()

    def match(self, method: str, path: str) -> RouteMatch | None:
        key = (method.upper(), path)
        if key in self._route_cache:
            return self._route_cache[key]
        for route in self.routes:
            match = route.matches(method, path)
            if match:
                self._route_cache[key] = match
                return match
        self._route_cache[key] = None
        return None

    def match_websocket(self, path: str) -> WebSocketRouteMatch | None:
        if path in self._websocket_route_cache:
            return self._websocket_route_cache[path]
        for route in self.websocket_routes:
            match = route.matches(path)
            if match:
                self._websocket_route_cache[path] = match
                return match
        self._websocket_route_cache[path] = None
        return None

    @staticmethod
    def _join_paths(prefix: str, path: str) -> str:
        prefix = prefix.rstrip("/")
        path = path if path.startswith("/") else f"/{path}"
        if not prefix:
            return path
        return f"{prefix}{path}"
