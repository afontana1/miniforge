from __future__ import annotations

from miniforge import App, Depends, HTTPException, JSONResponse, Request

app = App(debug=True)


class FakeDB:
    def __init__(self) -> None:
        self.users = {"1": {"id": 1, "name": "Ada"}, "2": {"id": 2, "name": "Grace"}}


def get_db() -> FakeDB:
    return FakeDB()


def require_token(request: Request) -> str:
    token = request.headers.get("x-token")
    if token != "secret":
        raise HTTPException(401, "Missing or invalid token")
    return token


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    return JSONResponse({"handled": True, "error": str(exc)}, status_code=400)


@app.get("/users/{user_id}")
async def get_user(user_id: int, db: FakeDB = Depends(get_db), token: str = Depends(require_token)):
    user = db.users.get(str(user_id))
    if user is None:
        raise HTTPException(404, "User not found")
    return {"user": user, "token": token}


@app.get("/search")
def search(tags: list[str], limit: int = 10):
    return {"tags": tags, "limit": limit}


@app.get("/explode")
def explode():
    raise ValueError("custom problem")
