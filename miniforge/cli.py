from __future__ import annotations

import argparse
from pathlib import Path

APP_TEMPLATE = '''from miniforge import App, Request

app = App(title="{project_name}")


@app.get("/")
async def home():
    return {{"message": "Hello from {project_name}"}}


@app.get("/hello/{{name}}").
async def hello(name: str):
    return {{"hello": name}}
'''
# Corrected at write time to avoid accidental format confusion.

TEST_TEMPLATE = '''from miniforge import TestClient
from {module_name} import app


def test_home():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"].startswith("Hello")
'''


def create_project(path: str, name: str | None = None, force: bool = False) -> Path:
    root = Path(path).resolve()
    if root.exists() and any(root.iterdir()) and not force:
        raise SystemExit(f"Directory {root} is not empty. Use --force to write files anyway.")
    root.mkdir(parents=True, exist_ok=True)
    project_name = name or root.name.replace("-", "_")
    module_name = "main"
    app_py = f'''from miniforge import App, Request\n\napp = App(title="{project_name}")\n\n\n@app.get("/")\nasync def home():\n    return {{"message": "Hello from {project_name}"}}\n\n\n@app.get("/hello/{{name}}")\nasync def hello(name: str):\n    return {{"hello": name}}\n'''
    (root / "main.py").write_text(app_py)
    (root / "test_main.py").write_text(TEST_TEMPLATE.format(module_name=module_name))
    (root / "README.md").write_text(f"# {project_name}\n\nRun with:\n\n```bash\nuvicorn main:app --reload\n```\n")
    return root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="miniforge", description="MiniForge ASGI helper CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="Create a starter MiniForge project")
    new.add_argument("path")
    new.add_argument("--name")
    new.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "new":
        root = create_project(args.path, name=args.name, force=args.force)
        print(f"Created MiniForge project at {root}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
