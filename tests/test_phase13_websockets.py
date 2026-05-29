import pytest

from miniforge import App, Router, WebSocket, WebSocketDisconnect


async def run_ws(app, path, incoming):
    sent = []
    messages = list(incoming)

    async def receive():
        if messages:
            return messages.pop(0)
        return {'type': 'websocket.disconnect', 'code': 1000}

    async def send(message):
        sent.append(message)

    scope = {'type': 'websocket', 'path': path, 'headers': [], 'query_string': b''}
    await app(scope, receive, send)
    return sent


@pytest.mark.asyncio
async def test_websocket_echo_route():
    app = App()

    @app.websocket('/ws/{room}')
    async def ws_endpoint(ws: WebSocket, room: str):
        await ws.accept()
        await ws.send_json({'room': room})
        text = await ws.receive_text()
        await ws.send_text(f'{room}:{text}')
        await ws.close()

    sent = await run_ws(app, '/ws/general', [
        {'type': 'websocket.connect'},
        {'type': 'websocket.receive', 'text': 'hello'},
    ])

    assert sent[0] == {'type': 'websocket.accept'}
    assert sent[1] == {'type': 'websocket.send', 'text': '{"room":"general"}'}
    assert sent[2] == {'type': 'websocket.send', 'text': 'general:hello'}
    assert sent[3]['type'] == 'websocket.close'


@pytest.mark.asyncio
async def test_websocket_router_include_and_typed_path_param():
    app = App()
    router = Router(prefix='/chat')

    @router.websocket('/rooms/{room_id:int}')
    async def room_socket(websocket: WebSocket, room_id: int):
        await websocket.accept()
        await websocket.send_json({'room_id': room_id, 'type': type(room_id).__name__})
        await websocket.close()

    app.include_router(router, prefix='/api')

    sent = await run_ws(app, '/api/chat/rooms/42', [{'type': 'websocket.connect'}])

    assert sent[0]['type'] == 'websocket.accept'
    assert sent[1] == {'type': 'websocket.send', 'text': '{"room_id":42,"type":"int"}'}


@pytest.mark.asyncio
async def test_unmatched_websocket_closes_with_policy_violation():
    app = App()

    sent = await run_ws(app, '/missing', [{'type': 'websocket.connect'}])

    assert sent == [{'type': 'websocket.close', 'code': 1008, 'reason': 'WebSocket route not found'}]


@pytest.mark.asyncio
async def test_websocket_disconnect_exception_can_be_caught():
    app = App()
    events = []

    @app.websocket('/ws')
    async def ws_endpoint(ws: WebSocket):
        await ws.accept()
        try:
            await ws.receive_text()
        except WebSocketDisconnect as exc:
            events.append(exc.code)

    sent = await run_ws(app, '/ws', [
        {'type': 'websocket.connect'},
        {'type': 'websocket.disconnect', 'code': 1001},
    ])

    assert sent == [{'type': 'websocket.accept'}]
    assert events == [1001]
