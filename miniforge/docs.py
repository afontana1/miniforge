from __future__ import annotations

import html
from typing import Any


def swagger_ui_html(openapi_url: str = "/openapi.json", title: str = "API docs") -> str:
    safe_url = html.escape(openapi_url, quote=True)
    safe_title = html.escape(title, quote=True)
    return f"""<!doctype html>
<html>
<head>
  <meta charset=\"utf-8\" />
  <title>{safe_title}</title>
  <link rel=\"stylesheet\" href=\"https://unpkg.com/swagger-ui-dist@5/swagger-ui.css\" />
</head>
<body>
  <div id=\"swagger-ui\"></div>
  <script src=\"https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js\"></script>
  <script>
    window.ui = SwaggerUIBundle({{
      url: \"{safe_url}\",
      dom_id: '#swagger-ui',
      presets: [SwaggerUIBundle.presets.apis],
      layout: \"BaseLayout\"
    }});
  </script>
</body>
</html>"""


def redoc_html(openapi_url: str = "/openapi.json", title: str = "API docs") -> str:
    safe_url = html.escape(openapi_url, quote=True)
    safe_title = html.escape(title, quote=True)
    return f"""<!doctype html>
<html>
<head>
  <meta charset=\"utf-8\" />
  <title>{safe_title}</title>
</head>
<body>
  <redoc spec-url=\"{safe_url}\"></redoc>
  <script src=\"https://cdn.redoc.ly/redoc/latest/bundles/redoc.standalone.js\"></script>
</body>
</html>"""
