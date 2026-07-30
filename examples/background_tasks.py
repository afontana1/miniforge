from __future__ import annotations

import asyncio
from pathlib import Path

from miniforge import App, BackgroundTask, BackgroundTasks, JSONResponse

app = App(debug=True)
LOG_FILE = Path('/tmp/miniforge-background.log')


def write_log(message: str) -> None:
    LOG_FILE.write_text(message + '\n', encoding='utf-8')


async def async_write_log(message: str) -> None:
    await asyncio.sleep(0)
    LOG_FILE.write_text(message + '\n', encoding='utf-8')


@app.post('/send-email')
async def send_email(background_tasks: BackgroundTasks):
    background_tasks.add_task(async_write_log, 'email queued')
    return {'accepted': True}


@app.post('/explicit-response')
def explicit_response(background_tasks: BackgroundTasks):
    background_tasks.add_task(write_log, 'injected task')
    return JSONResponse({'ok': True}, background=BackgroundTask(write_log, 'response task'))
