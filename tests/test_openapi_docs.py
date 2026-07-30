import json
from dataclasses import dataclass

import pytest

from miniforge import App, Body


async def call_raw(app, path="/", method="GET"):
    sent = []

    scope = {"type": "http", "method": method, "path": path, "query_string": b"", "headers": []}

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    await app(scope, receive, send)
    return sent[0], sent[1]


@pytest.mark.asyncio
async def test_openapi_json_endpoint_and_docs_json_alias():
    app = App(title="Docs API", version="2.0")

    @dataclass
    class UserOut:
        id: int
        name: str

    @app.get("/users/{user_id:int}", tags=["users"], summary="Read user", response_model=UserOut)
    def read_user(user_id: int, verbose: bool = False):
        return {"id": user_id, "name": "Aj", "verbose": verbose}

    start, body = await call_raw(app, "/openapi.json")
    assert start["status"] == 200
    document = json.loads(body["body"].decode())
    assert document["openapi"] == "3.1.0"
    operation = document["paths"]["/users/{user_id:int}"]["get"]
    assert operation["summary"] == "Read user"
    assert operation["parameters"][0]["in"] == "path"
    assert operation["parameters"][0]["schema"]["type"] == "integer"
    assert operation["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["name"]["type"] == "string"

    _, alias_body = await call_raw(app, "/docs-json")
    assert json.loads(alias_body["body"].decode())["info"] == {"title": "Docs API", "version": "2.0"}


@pytest.mark.asyncio
async def test_request_body_schema_in_openapi():
    app = App()

    @dataclass
    class ItemIn:
        name: str
        quantity: int

    @app.post("/items", tags=["items"], status_code=201)
    def create_item(item: ItemIn = Body()):
        return {"ok": True}

    _, body = await call_raw(app, "/openapi.json")
    document = json.loads(body["body"].decode())
    op = document["paths"]["/items"]["post"]
    assert "items" in [tag["name"] for tag in document["tags"]]
    assert op["responses"]["201"]["description"] == "Successful Response"
    assert op["requestBody"]["content"]["application/json"]["schema"]["required"] == ["name", "quantity"]


@pytest.mark.asyncio
async def test_swagger_and_redoc_html_endpoints():
    app = App(title="Browser Docs")

    start, body = await call_raw(app, "/docs")
    assert start["status"] == 200
    assert (b"content-type", b"text/html; charset=utf-8") in start["headers"]
    assert b"SwaggerUIBundle" in body["body"]
    assert b"/openapi.json" in body["body"]

    start, body = await call_raw(app, "/redoc")
    assert start["status"] == 200
    assert b"redoc" in body["body"].lower()
    assert b"/openapi.json" in body["body"]
