from miniforge import App, HTTPException, JSONResponse, RedirectResponse, Request, Router, timing_middleware

app = App(debug=True)
app.add_middleware(timing_middleware)


@app.middleware
async def add_powered_by_header(request: Request, call_next):
    response = await call_next(request)
    response.set_header("x-powered-by", "miniforge")
    return response


@app.get("/")
def home():
    return {"message": "miniforge works"}


@app.get("/hello/{name}")
def hello(name: str, excited: bool = False):
    suffix = "!" if excited else "."
    return {"message": f"Hello, {name}{suffix}"}


@app.get("/add")
def add(a: int, b: int):
    return {"result": a + b}


@app.get("/redirect")
def redirect():
    return RedirectResponse("/")


@app.get("/secret")
def secret():
    raise HTTPException(403, "Nope")


class TeapotError(Exception):
    pass


@app.exception_handler(TeapotError)
async def handle_teapot(request: Request, exc: TeapotError):
    return JSONResponse({"detail": str(exc)}, status_code=418)


@app.get("/teapot")
def teapot():
    raise TeapotError("short and stout")


api = Router(prefix="/api")


@api.get("/ping")
def ping():
    return {"pong": True}


app.include_router(api)
