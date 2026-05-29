from miniforge import App, AsyncTestClient, TestClient, WebSocket


def test_sync_test_client_get_and_json_body():
    app = App()

    @app.get('/hello/{name}')
    def hello(name: str, excited: bool = False):
        return {'name': name, 'excited': excited}

    client = TestClient(app)
    response = client.get('/hello/aj?excited=true')

    assert response.status_code == 200
    assert response.json() == {'name': 'aj', 'excited': True}
    assert response.headers['content-type'] == 'application/json'


def test_sync_test_client_post_json():
    app = App()

    @app.post('/echo')
    async def echo(request):
        return await request.json()

    client = TestClient(app)
    response = client.post('/echo', json_body={'ok': True})

    assert response.status_code == 200
    assert response.json() == {'ok': True}


async def test_async_test_client():
    app = App()

    @app.get('/')
    async def root():
        return 'hello'

    client = AsyncTestClient(app)
    response = await client.get('/')

    assert response.status_code == 200
    assert response.text == 'hello'


async def test_async_websocket_test_session():
    app = App()

    @app.websocket('/ws/{room}')
    async def ws(websocket: WebSocket, room: str):
        await websocket.accept()
        text = await websocket.receive_text()
        await websocket.send_json({'room': room, 'echo': text})

    client = AsyncTestClient(app)
    async with client.websocket_connect('/ws/lobby') as websocket:
        await websocket.send_text('hi')
        assert await websocket.receive_json() == {'room': 'lobby', 'echo': 'hi'}
