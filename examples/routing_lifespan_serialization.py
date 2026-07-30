from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from miniforge import App, Depends, Request

app = App(debug=True, title="MiniForge Routing Demo", version="0.5.0")


@app.on_startup
async def startup():
    app.state["started"] = True


@app.on_shutdown
def shutdown():
    app.state["stopped"] = True


class FakeDB:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def get_db():
    db = FakeDB()
    try:
        yield db
    finally:
        db.close()
        app.state["db_closed"] = True


@app.get("/users/me")
def me():
    return {"special": True}


@app.get("/users/{user_id:int}")
def user(user_id: int, db: FakeDB = Depends(get_db)):
    return {"user_id": user_id, "db_closed_before_response": db.closed}


@app.get("/files/{filepath:path}")
def file(filepath: str):
    return {"filepath": filepath}


@dataclass
class Event:
    id: UUID
    created_at: datetime
    tags: set[str]


@app.get("/events/{event_id:uuid}")
def event(event_id: UUID, request: Request):
    return Event(id=event_id, created_at=datetime(2026, 5, 28, 12, 0, 0), tags={"asgi", "mini"})
