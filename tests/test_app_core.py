import json

from miniforge import App, HTTPException, JSONResponse, Request


async def call_app(app, path="/", method="GET", query_string=b""):
    sent = []

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": query_string,
        "headers": [],
    }

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    await app(scope, receive, send)
    start, body = sent
    return start, json.loads(body["body"].decode())


async def test_parameter_injection_and_casting():
    app = App()

    @app.get("/add")
    def add(a: int, b: int):
        return {"result": a + b}

    start, body = await call_app(app, "/add", query_string=b"a=2&b=3")
    assert start["status"] == 200
    assert body == {"result": 5}


async def test_path_parameter_injection():
    app = App()

    @app.get("/users/{user_id}")
    def get_user(user_id: int):
        return {"user_id": user_id}

    start, body = await call_app(app, "/users/42")
    assert start["status"] == 200
    assert body == {"user_id": 42}


async def test_http_exception():
    app = App()

    @app.get("/secret")
    def secret():
        raise HTTPException(403, "Nope")

    start, body = await call_app(app, "/secret")
    assert start["status"] == 403
    assert body == {"detail": "Nope"}


async def test_middleware():
    app = App()

    @app.middleware
    async def add_header(request: Request, call_next):
        response = await call_next(request)
        response.set_header("x-test", "ok")
        return response

    @app.get("/")
    def home():
        return {"ok": True}

    start, body = await call_app(app)
    assert start["status"] == 200
    assert (b"x-test", b"ok") in start["headers"]
    assert body == {"ok": True}


async def test_exception_handler():
    app = App()

    class CustomError(Exception):
        pass

    @app.exception_handler(CustomError)
    async def handle_custom(request: Request, exc: CustomError):
        return JSONResponse({"custom": str(exc)}, status_code=499)

    @app.get("/boom")
    def boom():
        raise CustomError("boom")

    start, body = await call_app(app, "/boom")
    assert start["status"] == 499
    assert body == {"custom": "boom"}
