# Miniforge ASGI

A tiny educational ASGI web framework inspired by FastAPI and Starlette.

Miniforge focuses on the core pieces that make Python web frameworks work:

- ASGI application entrypoints
- routing and decorator registration
- request and response objects
- middleware chains
- exception handling
- dependency injection
- body validation
- OpenAPI documentation
- WebSockets
- lifespan startup and shutdown hooks
- background tasks
- static files and templates
- in-process HTTP and WebSocket testing
- small security and project scaffolding helpers

# How the Web Stack Works

One of the goals of Miniforge is to help you understand *why* frameworks like FastAPI work, not just how to use them.

## The Request Lifecycle

When a browser calls:

```http
GET /users/123 HTTP/1.1
Host: example.com
Authorization: Bearer eyJ...
```

the request usually passes through several systems before your Python endpoint runs. A realistic production path often looks like this:

```text
Browser or mobile client
    |
    v
DNS
    |
    v
CDN / edge network
    |
    v
Public load balancer
    |
    v
Reverse proxy / ingress
    |
    v
API gateway
    |
    v
Authentication service
    |
    v
ASGI server workers
    |
    v
Miniforge application
    |
    v
Middleware
    |
    v
Router
    |
    v
Dependency injection and validation
    |
    v
Endpoint handler
    |
    v
Database, cache, queues, and internal services
```

The response travels back through the same outer layers. Some layers may add headers, cache content, compress the body, write logs, or convert internal errors into standardized responses.

## Request Flow Diagrams

### Public HTTP Request

```text
[Client]
   |
   | HTTPS request
   v
[DNS] -> resolves example.com
   |
   v
[CDN / Edge]
   |  cached static assets may return here
   v
[Load Balancer]
   |  selects a healthy region, node, or backend pool
   v
[Reverse Proxy / Ingress]
   |  terminates TLS, normalizes headers, forwards request
   v
[API Gateway]
   |  rate limits, checks routing rules, enforces API policy
   v
[Auth Service]
   |  validates token or session, attaches identity claims
   v
[Uvicorn Worker]
   |  converts HTTP bytes into ASGI scope/receive/send
   v
[Miniforge App]
   |  middleware -> router -> dependencies -> endpoint
   v
[Database / Cache / Queue]
```

### Authenticated API Request

```text
Client
  |
  | Authorization header or session cookie
  v
API Gateway
  |
  | token introspection / JWT validation
  v
Authentication Service
  |
  | user id, scopes, tenant, roles
  v
Reverse Proxy
  |
  | x-request-id, x-forwarded-for, timeout budget
  v
ASGI Server
  |
  | scope = {"type": "http", "method": "GET", "path": "/users/123", ...}
  v
Miniforge Middleware
  |
  | logging, error handling, application-specific auth checks
  v
Route Handler
```

### Service-to-Service Request

```text
Internal service
  |
  | mTLS / service token
  v
Internal load balancer
  |
  v
Service mesh sidecar or reverse proxy
  |
  | retries, deadlines, tracing
  v
API gateway or internal ingress
  |
  v
Uvicorn
  |
  v
Miniforge endpoint
  |
  v
Database, cache, event broker, or another service
```

Not every deployment has every box. A local development setup might only be `browser -> Uvicorn -> Miniforge`. A production setup usually adds the surrounding systems so traffic can be secured, balanced, observed, throttled, and routed consistently.

## Ports, Sockets, and Servers

When you run:

```bash
uvicorn main:app --port 8000
```

Uvicorn:

1. Imports your `app` object.
2. Opens a TCP socket.
3. Binds that socket to port `8000`.
4. Listens for incoming connections.

Conceptually:

```python
socket.bind(("0.0.0.0", 8000))
socket.listen()
```

The operating system now knows that traffic arriving on port `8000` belongs to that process.

## What Uvicorn Actually Does

A common misconception is that Uvicorn performs application routing. It does not.

Uvicorn's job is:

- manage network sockets
- parse HTTP requests
- handle WebSocket connections
- translate network traffic into ASGI messages
- call your ASGI application

Conceptually:

```python
await app(scope, receive, send)
```

FastAPI and Miniforge are responsible for routing.

## What ASGI Means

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
| --- | --- |
| Synchronous | Asynchronous |
| HTTP only | HTTP + WebSockets + Lifespan |
| One request per worker/thread | Many concurrent I/O operations |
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

- own the socket
- listen on ports
- parse HTTP
- invoke the ASGI application

### FastAPI or Miniforge

The framework/application.

Responsibilities:

- routing
- middleware
- dependency injection
- validation
- request/response handling

The relationship is:

```text
Uvicorn
    |
    v
FastAPI / Miniforge
    |
    v
Your endpoint
```

## How Decorator Routing Works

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

The route is then registered inside the application's router. At request time the router searches for a matching route and executes the stored endpoint.

## Why Miniforge Exists

Miniforge intentionally exposes many of the concepts hidden inside larger frameworks:

- ASGI applications
- routing tables
- middleware chains
- dependency injection
- request/response conversion
- WebSockets
- lifespan events

The goal is educational clarity rather than feature parity with FastAPI.

## Install Locally

```bash
python -m pip install -e ".[dev]"
```

## Run HTTP Examples

```bash
uvicorn examples.background_tasks:app --reload
```

Try:

```bash
curl -X POST 'http://127.0.0.1:8000/send-email'
curl -X POST 'http://127.0.0.1:8000/explicit-response'
curl 'http://127.0.0.1:8000/openapi.json'
curl 'http://127.0.0.1:8000/docs'
```

## Run WebSocket Example

```bash
uvicorn examples.websockets:app --reload
```

Then connect a WebSocket client to:

```text
ws://127.0.0.1:8000/ws/echo/general
```

Example endpoint:

```python
from miniforge import App, WebSocket, WebSocketDisconnect

app = App(debug=True)

@app.websocket("/ws/echo/{room:str}")
async def echo(websocket: WebSocket, room: str):
    await websocket.accept()
    await websocket.send_json({"connected": True, "room": room})
    try:
        while True:
            text = await websocket.receive_text()
            await websocket.send_json({"room": room, "echo": text})
    except WebSocketDisconnect:
        return
```

## Background Tasks

Inject `BackgroundTasks` into an endpoint and add work that should run after the response body has been sent:

```python
from miniforge import App, BackgroundTasks

app = App()

async def send_email(to: str):
    ...

@app.post("/signup")
async def signup(background_tasks: BackgroundTasks):
    background_tasks.add_task(send_email, "user@example.com")
    return {"accepted": True}
```

You can also attach a task directly to a response:

```python
from miniforge import BackgroundTask, JSONResponse

return JSONResponse({"ok": True}, background=BackgroundTask(cleanup, "value"))
```

Background tasks are best for lightweight post-response work. For heavy or reliable jobs, enqueue work into a separate worker system.

## WebSocket API

Supported helpers:

```python
await websocket.accept()
await websocket.close(code=1000, reason="")
await websocket.receive_text()
await websocket.receive_bytes()
await websocket.receive_json()
await websocket.send_text("hello")
await websocket.send_bytes(b"hello")
await websocket.send_json({"hello": "world"})
```

WebSocket routes support the same path converters as HTTP routes:

```python
@app.websocket("/rooms/{room_id:int}")
async def room_socket(websocket: WebSocket, room_id: int):
    ...
```

## Route Converters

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

## Lifespan Hooks

```python
@app.on_startup
async def open_resources():
    app.state["db"] = "connected"

@app.on_shutdown
def close_resources():
    app.state.clear()
```

## Yield Dependencies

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

## OpenAPI and Interactive Docs

Docs endpoints:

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
uvicorn examples.openapi_docs:app --reload
```

Then open `/docs`, `/redoc`, or `/openapi.json`.

## In-Process Testing

Miniforge includes a tiny ASGI test client so apps can be tested without running Uvicorn.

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

## Static Files and Templates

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

This template layer is intentionally small and educational; it can be replaced by a fuller backend such as Jinja-style rendering.

## Production Polish and Ecosystem

Miniforge includes an internal route-match cache so repeated HTTP and WebSocket lookups avoid re-scanning the route table. This keeps the implementation simple while making the hot path closer to a real framework design.

The small ecosystem layer includes:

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

## Run Tests

```bash
PYTHONPATH=. pytest
```

Current test suite: `33 passed`.

## Current Limitations

This is still intentionally small and is not a replacement for a production framework.
