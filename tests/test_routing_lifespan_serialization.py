from __future__ import annotations

import json
from uuid import UUID

import pytest

from miniforge import App, Depends


async def call(app, method="GET", path="/", query_string=b"", body=b""):
    messages = []
    sent_body = False

    async def receive():
        nonlocal sent_body
        if sent_body:
            return {"type": "http.request", "body": b"", "more_body": False}
        sent_body = True
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        messages.append(message)

    scope = {"type": "http", "method": method, "path": path, "query_string": query_string, "headers": []}
    await app(scope, receive, send)
    return messages[0]["status"], json.loads(messages[1].get("body", b"").decode() or "null")


@pytest.mark.asyncio
async def test_typed_routes_and_static_priority():
    app = App()

    @app.get("/users/{user_id:int}")
    def user(user_id: int):
        return {"user_id": user_id}

    @app.get("/users/me")
    def me():
        return {"me": True}

    assert await call(app, path="/users/me") == (200, {"me": True})
    assert await call(app, path="/users/123") == (200, {"user_id": 123})
    status, _ = await call(app, path="/users/not-int")
    assert status == 404


@pytest.mark.asyncio
async def test_path_and_uuid_converters():
    app = App()

    @app.get("/files/{rest:path}")
    def file(rest: str):
        return {"rest": rest}

    @app.get("/things/{thing_id:uuid}")
    def thing(thing_id: UUID):
        return {"thing_id": thing_id}

    uid = "123e4567-e89b-12d3-a456-426614174000"
    assert await call(app, path="/files/a/b/c.txt") == (200, {"rest": "a/b/c.txt"})
    assert await call(app, path=f"/things/{uid}") == (200, {"thing_id": uid})


@pytest.mark.asyncio
async def test_lifespan_startup_and_shutdown():
    app = App()
    messages = []
    incoming = iter([
        {"type": "lifespan.startup"},
        {"type": "lifespan.shutdown"},
    ])

    @app.on_startup
    async def startup():
        app.state["started"] = True

    @app.on_shutdown
    def shutdown():
        app.state["stopped"] = True

    async def receive():
        return next(incoming)

    async def send(message):
        messages.append(message)

    await app({"type": "lifespan"}, receive, send)
    assert messages == [{"type": "lifespan.startup.complete"}, {"type": "lifespan.shutdown.complete"}]
    assert app.state == {"started": True, "stopped": True}


@pytest.mark.asyncio
async def test_yield_dependency_cleans_up_after_request():
    app = App()
    events = []

    def get_resource():
        events.append("enter")
        try:
            yield "resource"
        finally:
            events.append("exit")

    @app.get("/resource")
    def resource(value: str = Depends(get_resource)):
        events.append(f"handler:{value}")
        return {"value": value}

    assert await call(app, path="/resource") == (200, {"value": "resource"})
    assert events == ["enter", "handler:resource", "exit"]


@pytest.mark.asyncio
async def test_common_python_objects_are_json_serialized():
    from dataclasses import dataclass
    from datetime import datetime
    from decimal import Decimal
    from enum import Enum

    class Status(Enum):
        ok = "ok"

    @dataclass
    class Payload:
        total: Decimal
        when: datetime
        tags: set[str]
        status: Status

    app = App()

    @app.get("/payload")
    def payload():
        return Payload(total=Decimal("12.50"), when=datetime(2026, 5, 28, 12, 0), tags={"a", "b"}, status=Status.ok)

    status, body = await call(app, path="/payload")
    assert status == 200
    assert body["total"] == 12.5
    assert body["when"] == "2026-05-28T12:00:00"
    assert sorted(body["tags"]) == ["a", "b"]
    assert body["status"] == "ok"
