from pathlib import Path

from miniforge import App, StaticFiles, Templates, TestClient


def test_static_files_mount_serves_file(tmp_path: Path):
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "hello.txt").write_text("hello static", encoding="utf-8")

    app = App()
    app.mount("/static", StaticFiles(static_dir))

    response = TestClient(app).get("/static/hello.txt")

    assert response.status_code == 200
    assert response.text == "hello static"
    assert response.headers["content-type"].startswith("text/plain")


def test_static_files_prevent_path_traversal(tmp_path: Path):
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    app = App()
    app.mount("/static", StaticFiles(static_dir))

    response = TestClient(app).get("/static/../secret.txt")

    assert response.status_code == 404


def test_templates_render_escaped_variables(tmp_path: Path):
    templates_dir = tmp_path / "templates"
    templates_dir.mkdir()
    (templates_dir / "hello.html").write_text("<h1>Hello {{ name }}</h1>", encoding="utf-8")
    templates = Templates(templates_dir)

    app = App()

    @app.get("/")
    def home():
        return templates.response("hello.html", {"name": "<Aj>"})

    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert response.text == "<h1>Hello &lt;Aj&gt;</h1>"
    assert response.headers["content-type"].startswith("text/html")
