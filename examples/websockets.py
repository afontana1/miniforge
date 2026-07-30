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
        # Client went away; endpoint can clean up here.
        return
