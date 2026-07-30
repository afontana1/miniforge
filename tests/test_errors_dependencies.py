from __future__ import annotations

import json

import pytest

from miniforge import App, Depends, HTTPException, JSONResponse, Request


async def call_app(app, method="GET", path="/", query_string=b"", headers=None):
    sent = []
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": query_string,
        "headers": headers or [],
    }

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    await app(scope, receive, send)
    status = sent[0]["status"]
    body = sent[1].get("body", b"")
    return status, json.loads(body.decode() or "null")


@pytest.mark.asyncio
async def test_depends_resolves_dependency_and_request():
    app = App()

    def require_token(request: Request):
        token = request.headers.get("x-token")
        if token != "secret":
            raise HTTPException(401, "bad token")
        return token

    @app.get("/secure")
    def secure(token: str = Depends(require_token)):
        return {"token": token}

    status, body = await call_app(app, path="/secure", headers=[(b"x-token", b"secret")])
    assert status == 200
    assert body == {"token": "secret"}

    status, body = await call_app(app, path="/secure")
    assert status == 401
    assert body == {"detail": "bad token"}


@pytest.mark.asyncio
async def test_nested_dependencies_and_cache():
    app = App()
    calls = {"db": 0}

    def get_db():
        calls["db"] += 1
        return {"ok": True}

    def get_repo(db=Depends(get_db)):
        return {"db": db}

    @app.get("/items")
    def items(a=Depends(get_repo), b=Depends(get_db)):
        return {"a": a, "b": b, "calls": calls["db"]}

    status, body = await call_app(app, path="/items")
    assert status == 200
    assert body["calls"] == 1


@pytest.mark.asyncio
async def test_list_query_params():
    app = App()

    @app.get("/search")
    def search(tags: list[str]):
        return {"tags": tags}

    status, body = await call_app(app, path="/search", query_string=b"tags=a&tags=b")
    assert status == 200
    assert body == {"tags": ["a", "b"]}


@pytest.mark.asyncio
async def test_custom_exception_handler_still_works():
    app = App()

    @app.exception_handler(ValueError)
    def handle_value_error(request, exc):
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.get("/boom")
    def boom():
        raise ValueError("bad")

    status, body = await call_app(app, path="/boom")
    assert status == 400
    assert body == {"error": "bad"}
