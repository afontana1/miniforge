from miniforge import App, Router, Request, HTMLResponse

app = App(debug=True)


@app.get("/")
def home():
    return {"message": "hello from miniforge"}


@app.get("/hello")
async def hello(request: Request):
    name = request.query_params.get("name", "world")
    return {"hello": name}


@app.get("/page")
def page():
    return HTMLResponse("<h1>Hello from Miniforge</h1>")


users = Router(prefix="/users")


@users.get("/{user_id}")
def get_user(request: Request):
    return {
        "user_id": request.path_params["user_id"],
        "query": dict(request.query_params),
    }


app.include_router(users)
