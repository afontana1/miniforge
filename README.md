# Miniforge ASGI

A tiny educational ASGI web framework inspired by FastAPI/Starlette.

This package now includes Phases 1–17:

- Phase 1: ASGI application core
- Phase 2: routing and decorator registration
- Phase 3: request/response layer
- Phase 4: endpoint execution, return-value conversion, path/query injection
- Phase 5: function-style middleware
- Phase 6: structured error handling and debug responses
- Phase 7: lightweight dependency injection with `Depends`
- Phase 8: body validation and OpenAPI-lite docs JSON
- Phase 9: typed route converters and route priority
- Phase 10: ASGI lifespan startup/shutdown hooks
- Phase 11: `yield` dependencies with request cleanup
- Phase 12: JSON serialization for common Python objects
- Phase 13: WebSocket routes and a small `WebSocket` helper
- Phase 14: fuller OpenAPI generation
- Phase 15: Swagger UI/ReDoc documentation endpoints
- Phase 16: in-process HTTP/WebSocket test client
- Phase 17: background tasks



# How the Web Stack Works (Conceptual Guide)

One of the goals of Miniforge is to help you understand *why* frameworks like FastAPI work, not just how to use them.

## The request lifecycle

When a browser calls:

```http
GET /users/123 HTTP/1.1
Host: example.com
```

the following happens:

```text
Browser
    ↓
Creates HTTP request
    ↓
TCP/IP networking stack
    ↓
Internet
    ↓
Server machine
    ↓
Operating System
    ↓
Socket bound to port 8000
    ↓
Uvicorn (ASGI server)
    ↓
Miniforge/FastAPI application
    ↓
Router
    ↓
Endpoint handler
    ↓
Response
    ↓
Uvicorn
    ↓
Browser
```

The browser creates an HTTP request, which is serialized into bytes and transmitted over TCP. The operating system receives those bytes and delivers them to whichever process owns the destination port.

## Ports, sockets, and servers

When you run:

```bash
uvicorn main:app --port 8000
```

Uvicorn:

1. Imports your `app` object.
2. Opens a TCP socket.
3. Binds that socket to port 8000.
4. Listens for incoming connections.

Conceptually:

```python
socket.bind(("0.0.0.0", 8000))
socket.listen()
```

The operating system now knows:

> "Any traffic arriving on port 8000 belongs to this process."

## What Uvicorn actually does

A common misconception is that Uvicorn performs routing.

It does not.

Uvicorn's job is:

- Manage network sockets
- Parse HTTP requests
- Handle WebSocket connections
- Translate network traffic into ASGI messages
- Call your ASGI application

Conceptually:

```python
await app(scope, receive, send)
```

FastAPI and Miniforge are responsible for routing.

## What ASGI means

ASGI stands for:

```text
Asynchronous Server Gateway Interface
```

It is a specification describing how an application communicates with a server.

An ASGI application is simply an async callable:

```python
async def app(scope, receive, send):
    ...
```

or an object implementing:

```python
class App:
    async def __call__(self, scope, receive, send):
        ...
```

This is why Uvicorn can run:

- FastAPI
- Starlette
- Django ASGI
- Quart
- Miniforge

They all implement the same contract.

## ASGI vs WSGI

Before ASGI there was WSGI.

WSGI applications look like:

```python
def app(environ, start_response):
    ...
```

ASGI applications look like:

```python
async def app(scope, receive, send):
    ...
```

Major differences:

| WSGI | ASGI |
|--------|--------|
| Synchronous | Asynchronous |
| HTTP only | HTTP + WebSockets + Lifespan |
| One request per worker/thread | Massive concurrent I/O |
| Older Flask/Django model | FastAPI/Starlette model |

ASGI exists primarily to support:

- async/await
- WebSockets
- streaming responses
- high-concurrency I/O workloads

## FastAPI vs Uvicorn

These two are often confused.

### Uvicorn

Uvicorn is the server.

Responsibilities:

- Own the socket
- Listen on ports
- Parse HTTP
- Invoke the ASGI application

### FastAPI (or Miniforge)

The framework/application.

Responsibilities:

- Routing
- Middleware
- Dependency injection
- Validation
- Request/response handling

The relationship is:

```text
Uvicorn
    ↓ calls
FastAPI / Miniforge
    ↓ calls
Your endpoint
```

## How decorator routing works

When you write:

```python
@app.get("/users")
def list_users():
    ...
```

Python effectively executes:

```python
list_users = app.get("/users")(list_users)
```

The decorator stores metadata describing the route.

Conceptually:

```python
Route(
    method="GET",
    path="/users",
    endpoint=list_users,
)
```

The route is then registered inside the application's router.

At request time the router searches for a matching route and executes the stored endpoint.

## Why Miniforge exists

Miniforge intentionally exposes many of the concepts hidden inside larger frameworks:

- ASGI applications
- routing tables
- middleware chains
- dependency injection
- request/response conversion
- WebSockets
- lifespan events

The goal is educational clarity rather than feature parity with FastAPI.


## Install locally

```bash
python -m pip install -e ".[dev]"
```

## Run HTTP examples

```bash
uvicorn examples.phase17_background:app --reload
```

Try:

```bash
curl -X POST 'http://127.0.0.1:8000/send-email'
curl -X POST 'http://127.0.0.1:8000/explicit-response'
curl 'http://127.0.0.1:8000/openapi.json'
curl 'http://127.0.0.1:8000/docs'
```

## Run WebSocket example

```bash
uvicorn examples.phase13:app --reload
```

Then connect a WebSocket client to:

```text
ws://127.0.0.1:8000/ws/echo/general
```

Example endpoint:

```python
from miniforge import App, WebSocket, WebSocketDisconnect

app = App(debug=True)

@app.websocket('/ws/echo/{room:str}')
async def echo(websocket: WebSocket, room: str):
    await websocket.accept()
    await websocket.send_json({'connected': True, 'room': room})
    try:
        while True:
            text = await websocket.receive_text()
            await websocket.send_json({'room': room, 'echo': text})
    except WebSocketDisconnect:
        return
```


## Background tasks

Inject `BackgroundTasks` into an endpoint and add work that should run after the response body has been sent:

```python
from miniforge import App, BackgroundTasks

app = App()

async def send_email(to: str):
    ...

@app.post('/signup')
async def signup(background_tasks: BackgroundTasks):
    background_tasks.add_task(send_email, 'user@example.com')
    return {'accepted': True}
```

You can also attach a task directly to a response:

```python
from miniforge import BackgroundTask, JSONResponse

return JSONResponse({'ok': True}, background=BackgroundTask(cleanup, 'value'))
```

Background tasks are best for lightweight post-response work. For heavy or reliable jobs, enqueue work into a separate worker system.

## WebSocket API

Supported helpers:

```python
await websocket.accept()
await websocket.close(code=1000, reason='')
await websocket.receive_text()
await websocket.receive_bytes()
await websocket.receive_json()
await websocket.send_text('hello')
await websocket.send_bytes(b'hello')
await websocket.send_json({'hello': 'world'})
```

WebSocket routes support the same path converters as HTTP routes:

```python
@app.websocket('/rooms/{room_id:int}')
async def room_socket(websocket: WebSocket, room_id: int):
    ...
```

## Route converters

Supported path converters:

```text
{value}       string segment
{value:str}   string segment
{value:int}   integer
{value:float} float
{value:uuid}  UUID
{value:path}  catch-all path
```

Static routes are prioritized over dynamic routes, so `/users/me` wins over `/users/{user_id:int}`.

## Lifespan hooks

```python
@app.on_startup
async def open_resources():
    app.state['db'] = 'connected'

@app.on_shutdown
def close_resources():
    app.state.clear()
```

## Yield dependencies

```python
def get_resource():
    resource = acquire()
    try:
        yield resource
    finally:
        release(resource)
```

Cleanup runs after the endpoint result is converted into a response.

## Serialization

`JSONResponse` handles common Python types:

- dataclasses
- `datetime`, `date`, `time`
- `UUID`
- `Decimal`
- `Enum`
- `Path`
- sets/tuples/lists
- simple objects with `__dict__`

## Run tests

```bash
PYTHONPATH=. pytest
```

Current test suite: `33 passed`.

## Current limitations

This is still intentionally small. It does not yet implement static files, templates, or production-grade performance internals.


## Phase 14-15: OpenAPI and interactive docs

New docs endpoints:

- `GET /openapi.json` - OpenAPI 3.1-style document
- `GET /docs-json` - backwards-compatible alias
- `GET /docs` - Swagger UI page
- `GET /redoc` - ReDoc page

Route metadata is captured from decorators:

```python
@app.post(
    "/items",
    tags=["items"],
    summary="Create an item",
    status_code=201,
    response_model=ItemOut,
)
def create_item(item: ItemIn = Body()):
    return {...}
```

Run the docs example:

```bash
uvicorn examples.phase14_15:app --reload
```

Then open `/docs`, `/redoc`, or `/openapi.json`.


## Phase 16: in-process testing

Phase 16 adds a tiny ASGI test client so apps can be tested without running Uvicorn.

```python
from miniforge import App, TestClient

app = App()

@app.get("/hello/{name}")
def hello(name: str):
    return {"hello": name}

client = TestClient(app)
response = client.get("/hello/aj")

assert response.status_code == 200
assert response.json() == {"hello": "aj"}
```

For async tests and WebSockets:

```python
from miniforge import App, AsyncTestClient, WebSocket

app = App()

@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    await websocket.send_text(await websocket.receive_text())

async def test_ws():
    client = AsyncTestClient(app)
    async with client.websocket_connect("/ws") as websocket:
        await websocket.send_text("hi")
        assert await websocket.receive_text() == "hi"
```

## Phase 18: Static files and templates

Mount a static directory as a nested ASGI app:

```python
from pathlib import Path
from miniforge import App, StaticFiles

app = App()
app.mount("/static", StaticFiles(Path(__file__).parent / "static"))
```

Render tiny zero-dependency templates with escaped `{{ variable }}` interpolation:

```python
from miniforge import Templates

templates = Templates("templates")

@app.get("/")
def home(name: str = "MiniForge"):
    return templates.response("hello.html", {"name": name})
```

This template layer is intentionally small and educational; it is designed so a future phase can swap in a fuller backend such as Jinja-style rendering.

## Final phases: production polish and ecosystem

Phase 19 adds an internal route-match cache so repeated HTTP and WebSocket lookups avoid re-scanning the route table. This keeps the implementation simple while making the hot path closer to a real framework design.

Phase 20 adds a small ecosystem layer:

- `miniforge new my_app` project scaffolding CLI
- `require_basic_auth()` helper
- `verify_password()` constant-time comparison helper
- `SignedCookieSession` for signed, client-side JSON session cookies

Example:

```python
from miniforge import App, Depends, Request, require_basic_auth

app = App()


def current_user(request: Request):
    return require_basic_auth(request).username


@app.get("/private")
async def private(user: str = Depends(current_user)):
    return {"user": user}
```

Create a starter project:

```bash
miniforge new my_app
cd my_app
uvicorn main:app --reload
```
