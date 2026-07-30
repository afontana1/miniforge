import asyncio

from miniforge import App, BackgroundTask, BackgroundTasks, JSONResponse, TestClient


def test_background_tasks_run_after_response():
    events = []
    app = App()

    def record(value):
        events.append(value)

    @app.post('/work')
    def work(background_tasks: BackgroundTasks):
        background_tasks.add_task(record, 'done')
        return {'accepted': True}

    response = TestClient(app).post('/work')

    assert response.status_code == 200
    assert response.json() == {'accepted': True}
    assert events == ['done']


def test_async_background_task_runs():
    events = []
    app = App()

    async def record(value):
        await asyncio.sleep(0)
        events.append(value)

    @app.post('/async-work')
    async def async_work(background_tasks: BackgroundTasks):
        background_tasks.add_task(record, 'async-done')
        return {'accepted': True}

    response = TestClient(app).post('/async-work')

    assert response.status_code == 200
    assert events == ['async-done']


def test_response_background_and_injected_background_are_combined():
    events = []
    app = App()

    def record(value):
        events.append(value)

    @app.get('/combined')
    def combined(background_tasks: BackgroundTasks):
        background_tasks.add_task(record, 'injected')
        return JSONResponse({'ok': True}, background=BackgroundTask(record, 'response'))

    response = TestClient(app).get('/combined')

    assert response.status_code == 200
    assert response.json() == {'ok': True}
    assert events == ['response', 'injected']
