import base64
import subprocess
import sys
from pathlib import Path

from miniforge import App, Depends, JSONResponse, Request, SignedCookieSession, TestClient, require_basic_auth, verify_password
from miniforge.cli import create_project


def auth_header(username="admin", password="secret"):
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"authorization": f"Basic {token}"}


def test_basic_auth_dependency():
    app = App()

    def current_user(request: Request):
        creds = require_basic_auth(request)
        assert verify_password(creds.password, "secret")
        return creds.username

    @app.get("/private")
    async def private(user: str = Depends(current_user)):
        return {"user": user}

    client = TestClient(app)
    assert client.get("/private").status_code == 401
    response = client.get("/private", headers=auth_header())
    assert response.status_code == 200
    assert response.json() == {"user": "admin"}


def test_signed_cookie_session_roundtrip():
    app = App()
    sessions = SignedCookieSession("test-secret")

    @app.get("/counter")
    async def counter(request: Request):
        data = sessions.load(request)
        data["count"] = data.get("count", 0) + 1
        return JSONResponse(data, headers=sessions.save_headers(data))

    client = TestClient(app)
    first = client.get("/counter")
    assert first.json() == {"count": 1}
    cookie = first.headers["set-cookie"].split(";", 1)[0]
    second = client.get("/counter", headers={"cookie": cookie})
    assert second.json() == {"count": 2}


def test_router_match_cache_is_used():
    app = App()

    @app.get("/items/{item_id:int}")
    async def item(item_id: int):
        return {"id": item_id}

    client = TestClient(app)
    assert client.get("/items/1").json() == {"id": 1}
    assert ("GET", "/items/1") in app.router._route_cache
    assert client.get("/items/1").json() == {"id": 1}


def test_cli_create_project(tmp_path):
    root = create_project(str(tmp_path / "demo"), name="demo")
    assert (root / "main.py").exists()
    assert "uvicorn main:app" in (root / "README.md").read_text()
