from dataclasses import dataclass
import json

import pytest

from miniforge import App, Body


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

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": query_string,
        "headers": [(b"content-type", b"application/json")],
    }
    await app(scope, receive, send)
    status = messages[0]["status"]
    response_body = messages[1].get("body", b"")
    return status, json.loads(response_body.decode() or "null")


@pytest.mark.asyncio
async def test_dataclass_body_validation_success():
    app = App()

    @dataclass
    class UserIn:
        name: str
        age: int
        active: bool = True

    @app.post("/users")
    async def create_user(user: UserIn = Body()):
        return {"name": user.name, "age": user.age, "active": user.active}

    status, body = await call(app, "POST", "/users", body=b'{"name":"Aj","age":"47"}')
    assert status == 200
    assert body == {"name": "Aj", "age": 47, "active": True}


@pytest.mark.asyncio
async def test_dataclass_body_validation_error():
    app = App()

    @dataclass
    class UserIn:
        name: str
        age: int

    @app.post("/users")
    async def create_user(user: UserIn = Body()):
        return {"ok": True}

    status, body = await call(app, "POST", "/users", body=b'{"name":"Aj","age":"bad"}')
    assert status == 422
    assert body["detail"][0]["loc"] == ["body", "user", "age"]


@pytest.mark.asyncio
async def test_docs_json_contains_routes_and_body_schema():
    app = App(title="Test API", version="1.2.3")

    @dataclass
    class UserIn:
        name: str
        age: int

    @app.post("/users", summary="Create user", tags=["users"])
    async def create_user(user: UserIn = Body()):
        return {"ok": True}

    status, body = await call(app, "GET", "/docs-json")
    assert status == 200
    assert body["info"] == {"title": "Test API", "version": "1.2.3"}
    assert body["paths"]["/users"]["post"]["summary"] == "Create user"
    schema = body["paths"]["/users"]["post"]["requestBody"]["content"]["application/json"]["schema"]
    assert schema["properties"]["age"]["type"] == "integer"
