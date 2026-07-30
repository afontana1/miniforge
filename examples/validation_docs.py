from dataclasses import dataclass

from miniforge import App, Body

app = App(title="MiniForge Validation Demo")


@dataclass
class CreateUser:
    name: str
    age: int
    active: bool = True


@app.post("/users", summary="Create a user", tags=["users"])
async def create_user(user: CreateUser = Body()):
    return {
        "name": user.name,
        "age": user.age,
        "active": user.active,
    }


@app.get("/search", summary="Search with typed query params", tags=["search"])
def search(q: str, limit: int = 10):
    return {"q": q, "limit": limit}
