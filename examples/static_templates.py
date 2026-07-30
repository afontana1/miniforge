from pathlib import Path

from miniforge import App, StaticFiles, Templates

BASE = Path(__file__).parent
app = App(title="MiniForge Static and Templates Demo")
app.mount("/static", StaticFiles(BASE / "static"))
templates = Templates(BASE / "templates")


@app.get("/")
def home(name: str = "MiniForge"):
    return templates.response("hello.html", {"name": name})
