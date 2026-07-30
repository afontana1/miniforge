from dataclasses import dataclass

from miniforge import App, Body

app = App(title="MiniForge Docs Demo", version="0.7.0")


@dataclass
class ItemIn:
    name: str
    quantity: int
    active: bool = True


@dataclass
class ItemOut:
    id: int
    name: str
    quantity: int
    active: bool


@app.get("/items/{item_id:int}", tags=["items"], summary="Read one item", response_model=ItemOut)
def read_item(item_id: int, include_inactive: bool = False):
    """Fetch a single item by integer id."""
    return {"id": item_id, "name": "hammer", "quantity": 3, "active": include_inactive}


@app.post("/items", tags=["items"], summary="Create an item", status_code=201, response_model=ItemOut)
def create_item(item: ItemIn = Body()):
    return {"id": 1, "name": item.name, "quantity": item.quantity, "active": item.active}
