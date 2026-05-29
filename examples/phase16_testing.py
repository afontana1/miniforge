from miniforge import App, AsyncTestClient, TestClient, WebSocket

app = App()


@app.get("/")
def home():
    return {"message": "test me without uvicorn"}


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    text = await websocket.receive_text()
    await websocket.send_text(f"echo: {text}")


def test_http_example():
    client = TestClient(app)
    assert client.get("/").json() == {"message": "test me without uvicorn"}


async def test_websocket_example():
    client = AsyncTestClient(app)
    async with client.websocket_connect("/ws") as websocket:
        await websocket.send_text("hello")
        assert await websocket.receive_text() == "echo: hello"
