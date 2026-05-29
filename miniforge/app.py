from __future__ import annotations

import contextlib
import inspect
import traceback
from collections.abc import AsyncGenerator, Generator
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, TypeVar, get_args, get_origin, get_type_hints

from .background import BackgroundTasks
from .dependencies import Depends
from .exceptions import HTTPException
from .requests import Request
from .websockets import WebSocket, WebSocketDisconnect
from .responses import HTMLResponse, JSONResponse, Response, response_from_result
from .routing import Router, Route, RouteMatch
from .validation import Body, ValidationError, coerce_value, is_body_marker, schema_for_type

ExceptionHandler = Callable[[Request, Exception], Response | Awaitable[Response]]
MiddlewareFunc = Callable[[Request, Callable[[Request], Awaitable[Response]]], Awaitable[Response]]
LifespanFunc = Callable[[], Any]
T = TypeVar("T")


@dataclass
class Mount:
    path: str
    app: Any
    name: str | None = None


class App:
    """A tiny ASGI framework app.

    Uvicorn can run this object because it implements:
        async def __call__(self, scope, receive, send)
    """

    def __init__(self, debug: bool = False, title: str = "MiniForge", version: str = "0.6.0") -> None:
        self.debug = debug
        self.title = title
        self.version = version
        self.router = Router()
        self.user_middleware: list[MiddlewareFunc] = []
        self.exception_handlers: dict[type[Exception], ExceptionHandler] = {}
        self.startup_handlers: list[LifespanFunc] = []
        self.shutdown_handlers: list[LifespanFunc] = []
        self.state: dict[str, Any] = {}
        self.mounts: list[Mount] = []

    def route(self, method: str, path: str, **metadata: Any):
        return self.router.route(method, path, **metadata)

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

    def websocket(self, path: str, **metadata: Any):
        return self.router.websocket(path, **metadata)

    def include_router(self, router: Router, prefix: str = "") -> None:
        self.router.include_router(router, prefix=prefix)

    def mount(self, path: str, app: Any, name: str | None = None) -> None:
        """Mount another ASGI app at a path prefix.

        Example:
            app.mount("/static", StaticFiles("static"))
        """
        if not path.startswith("/"):
            raise ValueError("Mount path must start with /")
        mount_path = path.rstrip("/") or "/"
        self.mounts.append(Mount(mount_path, app, name))
        self.mounts.sort(key=lambda mount: len(mount.path), reverse=True)

    def middleware(self, func: MiddlewareFunc) -> MiddlewareFunc:
        self.user_middleware.append(func)
        return func

    def add_middleware(self, func: MiddlewareFunc) -> None:
        self.user_middleware.append(func)

    def exception_handler(self, exc_type: type[Exception]):
        def decorator(func: ExceptionHandler) -> ExceptionHandler:
            self.exception_handlers[exc_type] = func
            return func
        return decorator

    def on_startup(self, func: LifespanFunc) -> LifespanFunc:
        self.startup_handlers.append(func)
        return func

    def on_shutdown(self, func: LifespanFunc) -> LifespanFunc:
        self.shutdown_handlers.append(func)
        return func

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        scope_type = scope.get("type")
        if scope_type == "lifespan":
            await self._handle_lifespan(receive, send)
            return
        if scope_type == "websocket":
            await self._handle_websocket(scope, receive, send)
            return
        if scope_type != "http":
            await JSONResponse({"detail": f"Unsupported scope type: {scope_type}"}, status_code=500)(scope, receive, send)
            return

        mounted = self._match_mount(scope)
        if mounted is not None:
            mount, child_scope = mounted
            await mount.app(child_scope, receive, send)
            return

        if scope.get("method") == "GET" and scope.get("path") in {"/docs-json", "/openapi.json"}:
            await JSONResponse(self.openapi())(scope, receive, send)
            return
        if scope.get("method") == "GET" and scope.get("path") == "/docs":
            from .docs import swagger_ui_html
            await HTMLResponse(swagger_ui_html(openapi_url="/openapi.json", title=f"{self.title} - Swagger UI"))(scope, receive, send)
            return
        if scope.get("method") == "GET" and scope.get("path") == "/redoc":
            from .docs import redoc_html
            await HTMLResponse(redoc_html(openapi_url="/openapi.json", title=f"{self.title} - ReDoc"))(scope, receive, send)
            return

        match = self.router.match(scope.get("method", ""), scope.get("path", ""))
        request = Request(scope, receive, path_params=(match.path_params if match else {}))
        request.app = self  # convenience: request.app.state etc.
        request.background = BackgroundTasks()

        async def endpoint_handler(req: Request) -> Response:
            return await self._dispatch(req, match)

        handler = endpoint_handler
        for middleware in reversed(self.user_middleware):
            next_handler = handler

            async def wrapped(req: Request, middleware=middleware, next_handler=next_handler) -> Response:
                result = await middleware(req, next_handler)
                return response_from_result(result)

            handler = wrapped

        try:
            response = await handler(request)
            self._attach_background_tasks(response, request.background)
        except Exception as exc:
            response = await self._handle_exception(request, exc)

        await response(scope, receive, send)


    def _attach_background_tasks(self, response: Response, background: BackgroundTasks) -> None:
        if not background:
            return
        if response.background is None:
            response.background = background
        elif isinstance(response.background, BackgroundTasks):
            response.background.extend(background)
        else:
            combined = BackgroundTasks([response.background])
            combined.extend(background)
            response.background = combined


    def _match_mount(self, scope: dict) -> tuple[Mount, dict] | None:
        path = scope.get("path", "")
        for mount in self.mounts:
            prefix = mount.path
            if path == prefix or path.startswith(prefix + "/"):
                child_path = path[len(prefix):] or "/"
                child_scope = dict(scope)
                child_scope["path"] = child_path
                child_scope["raw_path"] = child_path.encode("latin-1")
                child_scope["root_path"] = (scope.get("root_path", "") + prefix).rstrip("/")
                return mount, child_scope
        return None

    async def _handle_lifespan(self, receive: Any, send: Any) -> None:
        while True:
            message = await receive()
            typ = message.get("type")
            if typ == "lifespan.startup":
                try:
                    for handler in self.startup_handlers:
                        result = handler()
                        if inspect.isawaitable(result):
                            await result
                    await send({"type": "lifespan.startup.complete"})
                except Exception as exc:
                    await send({"type": "lifespan.startup.failed", "message": str(exc)})
            elif typ == "lifespan.shutdown":
                try:
                    for handler in reversed(self.shutdown_handlers):
                        result = handler()
                        if inspect.isawaitable(result):
                            await result
                    await send({"type": "lifespan.shutdown.complete"})
                except Exception as exc:
                    await send({"type": "lifespan.shutdown.failed", "message": str(exc)})
                return


    async def _handle_websocket(self, scope: dict, receive: Any, send: Any) -> None:
        match = self.router.match_websocket(scope.get("path", ""))
        if match is None:
            await send({"type": "websocket.close", "code": 1008, "reason": "WebSocket route not found"})
            return

        websocket = WebSocket(scope, receive, send, path_params=match.path_params)
        websocket.app = self
        try:
            await self._call_websocket_endpoint(match.route.endpoint, websocket)
        except WebSocketDisconnect:
            return
        except Exception:
            # If user code errors before accepting, reject the handshake. If it errors after
            # accepting, close with an internal-error code.
            code = 1011 if websocket.accepted else 1008
            reason = "Internal WebSocket Error"
            if self.debug:
                reason = reason[:120]
            await websocket.close(code=code, reason=reason)

    async def _call_websocket_endpoint(self, func: Callable[..., Any], websocket: WebSocket) -> Any:
        sig = inspect.signature(func)
        try:
            type_hints = get_type_hints(func)
        except Exception:
            type_hints = {}
        kwargs: dict[str, Any] = {}
        for name, param in sig.parameters.items():
            annotation = type_hints.get(name, param.annotation)
            if name in {"websocket", "ws"} or annotation is WebSocket:
                kwargs[name] = websocket
            elif name in websocket.path_params:
                kwargs[name] = self._cast_value(websocket.path_params[name], annotation, loc=["path", name])
            elif param.default is not inspect.Parameter.empty:
                kwargs[name] = param.default
            else:
                raise TypeError(f"Cannot resolve websocket endpoint parameter {name!r}")
        result = func(**kwargs)
        if inspect.isawaitable(result):
            return await result
        return result

    async def _dispatch(self, request: Request, match: RouteMatch | None) -> Response:
        if match is None:
            raise HTTPException(404, "Not Found")
        async with contextlib.AsyncExitStack() as exit_stack:
            result = await self._call_with_injection(match.route.endpoint, request, cache={}, exit_stack=exit_stack)
            return response_from_result(result)

    async def _resolve_dependency(self, dependency: Callable[..., Any], request: Request, cache: dict[Callable[..., Any], Any], exit_stack: contextlib.AsyncExitStack) -> Any:
        if inspect.isasyncgenfunction(dependency):
            cm = contextlib.asynccontextmanager(dependency)
            return await exit_stack.enter_async_context(cm(**await self._build_kwargs(dependency, request, cache, exit_stack)))
        if inspect.isgeneratorfunction(dependency):
            cm = contextlib.contextmanager(dependency)
            return exit_stack.enter_context(cm(**await self._build_kwargs(dependency, request, cache, exit_stack)))
        return await self._call_with_injection(dependency, request, cache, exit_stack)

    async def _build_kwargs(self, func: Callable[..., Any], request: Request, cache: dict[Callable[..., Any], Any], exit_stack: contextlib.AsyncExitStack) -> dict[str, Any]:
        sig = inspect.signature(func)
        try:
            type_hints = get_type_hints(func)
        except Exception:
            type_hints = {}
        kwargs: dict[str, Any] = {}

        for name, param in sig.parameters.items():
            annotation = type_hints.get(name, param.annotation)
            if name == "request" or annotation is Request:
                kwargs[name] = request
                continue
            if name in {"background_tasks", "background"} or annotation is BackgroundTasks:
                kwargs[name] = request.background
                continue
            if isinstance(param.default, Depends):
                dependency = param.default.dependency
                if param.default.use_cache and dependency in cache:
                    kwargs[name] = cache[dependency]
                else:
                    value = await self._resolve_dependency(dependency, request, cache, exit_stack)
                    if param.default.use_cache:
                        cache[dependency] = value
                    kwargs[name] = value
                continue

            if name in request.path_params:
                value = request.path_params[name]
            elif is_body_marker(param.default):
                body_marker = param.default
                try:
                    data = await request.json()
                except Exception:
                    raise HTTPException(400, "Invalid JSON body")
                if body_marker.embed and isinstance(data, dict):
                    data = data.get(name, body_marker.default)
                if data is None and body_marker.default is not inspect.Parameter.empty:
                    data = body_marker.default
                try:
                    kwargs[name] = coerce_value(data, annotation, ["body", name])
                except ValidationError as exc:
                    raise HTTPException(422, exc.errors)
                continue
            elif name in request.query_params:
                value = request.query_params.getall(name)
                if not self._expects_list(annotation):
                    value = value[-1]
            elif param.default is not inspect.Parameter.empty:
                value = param.default
            else:
                raise HTTPException(422, [{"loc": ["parameter", name], "msg": "Field required", "type": "value_error.missing"}])

            try:
                kwargs[name] = self._cast_value(value, annotation, loc=["parameter", name])
            except ValidationError as exc:
                raise HTTPException(422, exc.errors)
        return kwargs

    async def _call_with_injection(self, func: Callable[..., Any], request: Request, cache: dict[Callable[..., Any], Any], exit_stack: contextlib.AsyncExitStack) -> Any:
        kwargs = await self._build_kwargs(func, request, cache, exit_stack)
        result = func(**kwargs)
        if inspect.isawaitable(result):
            result = await result
        return result

    def _expects_list(self, annotation: Any) -> bool:
        return get_origin(annotation) in {list, tuple}

    def _cast_value(self, value: Any, annotation: Any, loc: list[str] | None = None) -> Any:
        if annotation is inspect.Parameter.empty or annotation is Any:
            return value

        origin = get_origin(annotation)
        args = get_args(annotation)

        if origin in {list, tuple}:
            inner_type = args[0] if args else str
            values = value if isinstance(value, list) else [value]
            casted = [self._cast_value(item, inner_type, loc=(loc or []) + [str(index)]) for index, item in enumerate(values)]
            return tuple(casted) if origin is tuple else casted

        if annotation is str:
            return str(value)
        if isinstance(value, annotation) if isinstance(annotation, type) else False:
            return value

        try:
            if annotation is bool:
                if isinstance(value, bool):
                    return value
                normalized = str(value).lower()
                if normalized in {"true", "1", "yes", "on"}:
                    return True
                if normalized in {"false", "0", "no", "off"}:
                    return False
                raise ValueError(f"cannot parse bool from {value!r}")
            if annotation in {int, float}:
                return annotation(value)
        except Exception:
            name = getattr(annotation, "__name__", str(annotation))
            raise ValidationError([{"loc": loc or ["parameter"], "msg": f"Invalid {name}", "type": f"type_error.{name}"}])
        return value

    def openapi(self) -> dict[str, Any]:
        """Return a small but valid OpenAPI document for registered HTTP routes."""
        paths: dict[str, Any] = {}
        tags: list[dict[str, str]] = []
        seen_tags: set[str] = set()

        for route in self.router.routes:
            operation = self._openapi_operation(route)
            for tag in operation.get("tags", []):
                if tag not in seen_tags:
                    seen_tags.add(tag)
                    tags.append({"name": tag})
            paths.setdefault(route.path, {})[route.method.lower()] = operation

        document: dict[str, Any] = {
            "openapi": "3.1.0",
            "info": {"title": self.title, "version": self.version},
            "paths": paths,
        }
        if tags:
            document["tags"] = tags
        return document

    def docs(self) -> dict[str, Any]:
        """Backward-compatible alias for earlier phases."""
        return self.openapi()

    def _openapi_operation(self, route: Route) -> dict[str, Any]:
        sig = inspect.signature(route.endpoint)
        try:
            type_hints = get_type_hints(route.endpoint)
        except Exception:
            type_hints = {}

        params: list[dict[str, Any]] = []
        body_schema = None

        for name, param in sig.parameters.items():
            annotation = type_hints.get(name, param.annotation)
            if name == "request" or annotation is Request or isinstance(param.default, Depends):
                continue
            if is_body_marker(param.default):
                body_schema = schema_for_type(annotation)
                continue

            location = "path" if name in route.param_names else "query"
            params.append({
                "name": name,
                "in": location,
                "required": location == "path" or param.default is inspect.Parameter.empty,
                "schema": schema_for_type(annotation),
            })

        metadata = route.metadata
        operation_id = metadata.get("operation_id") or f"{route.name}_{route.method.lower()}_{route.path.strip('/').replace('/', '_').replace('{', '').replace('}', '').replace(':', '_')}"
        operation: dict[str, Any] = {
            "operationId": operation_id,
            "summary": metadata.get("summary") or (route.name.replace("_", " ").title() if route.name else None),
            "tags": metadata.get("tags", []),
            "parameters": params,
            "responses": self._openapi_responses(metadata),
        }
        description = metadata.get("description") or inspect.getdoc(route.endpoint)
        if description:
            operation["description"] = description
        if body_schema is not None:
            operation["requestBody"] = {
                "required": True,
                "content": {"application/json": {"schema": body_schema}},
            }
        return {k: v for k, v in operation.items() if v is not None}

    def _openapi_responses(self, metadata: dict[str, Any]) -> dict[str, Any]:
        status_code = str(metadata.get("status_code", 200))
        response_schema = metadata.get("response_schema")
        response_model = metadata.get("response_model")
        if response_schema is None and response_model is not None:
            response_schema = schema_for_type(response_model)

        success: dict[str, Any] = {"description": metadata.get("response_description", "Successful Response")}
        if response_schema is not None:
            success["content"] = {"application/json": {"schema": response_schema}}

        responses = {status_code: success}
        responses.setdefault("422", {"description": "Validation Error"})
        return responses

    async def _handle_exception(self, request: Request, exc: Exception) -> Response:
        handler = self._lookup_exception_handler(type(exc))
        if handler is not None:
            result = handler(request, exc)
            if inspect.isawaitable(result):
                result = await result
            return response_from_result(result)

        if isinstance(exc, HTTPException):
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)

        if self.debug:
            return JSONResponse({"detail": str(exc), "type": exc.__class__.__name__, "traceback": traceback.format_exc().splitlines()}, status_code=500)
        return JSONResponse({"detail": "Internal Server Error"}, status_code=500)

    def _lookup_exception_handler(self, exc_type: type[Exception]) -> ExceptionHandler | None:
        for candidate in exc_type.__mro__:
            handler = self.exception_handlers.get(candidate)
            if handler is not None:
                return handler
        return None
