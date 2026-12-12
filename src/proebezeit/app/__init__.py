"""Proebezeit web app (Application layer). Binds to 127.0.0.1 only.

Back end and front end are separated by one boundary (DECISION_LOG B28):
- ``frontend/`` is static (HTML, CSS, JS, fonts, icons) and is served read-only from an extension
  allow-list; it contains no data and calls only ``/api/*`` on the same origin.
- ``/api/*`` returns JSON (or a CSV/JSONL download) and never HTML; it is guarded by the Host check,
  the per-launch cookie token, and for every state-changing request a same-origin proof
  (``X-Proebezeit`` header, Origin, Sec-Fetch-Site) - see ``security.py``.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import IO, Any

from flask import Flask, Request, Response, abort, send_from_directory

from proebezeit.app import api, intake_api, security

DEFAULT_PORT = 5173
ROOT = Path(__file__).resolve().parents[3]
FRONTEND = ROOT / "frontend"
PAGES = {"": "index.html", "intake": "intake.html"}
STATIC_TYPES = {".js", ".css", ".woff2", ".svg", ".txt", ".html", ".png", ".ico"}


class MemoryRequest(Request):
    """Uploaded files stay in RAM: Werkzeug would spool parts above 500 KB to a temporary file on
    disk, which a CV must never touch (S4). The body is capped by ``MAX_CONTENT_LENGTH``."""

    def _get_file_stream(
        self, total_content_length: int | None, content_type: str | None,
        filename: str | None = None, content_length: int | None = None,
    ) -> IO[bytes]:  # fmt: skip
        return io.BytesIO()


def create_app(
    port: int = DEFAULT_PORT,
    frontend: Path = FRONTEND,
    workspaces: Path | None = None,
    cache: Path | None = None,
) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.request_class = MemoryRequest
    app.config["MAX_CONTENT_LENGTH"] = security.MAX_UPLOAD
    app.config["PZ_WORKSPACES"] = str(workspaces or ROOT / "workspaces")
    app.config["PZ_CACHE"] = str(cache or ROOT / "cache")
    app.json.sort_keys = False  # type: ignore[attr-defined]
    token = security.install(app, port)
    app.config["PZ_TOKEN"] = token
    app.register_blueprint(api.bp)
    app.register_blueprint(intake_api.bp)

    def page(name: str) -> Response:
        resp = send_from_directory(frontend, name)
        resp.set_cookie(security.COOKIE, token, httponly=True, samesite="Strict", path="/")
        return resp

    @app.get("/")
    def index() -> Response:
        return page(PAGES[""])

    @app.get("/intake")
    def intake() -> Response:
        return page(PAGES["intake"])

    @app.get("/<path:path>")
    def static_files(path: str) -> Any:
        if path.startswith("api/") or Path(path).suffix.lower() not in STATIC_TYPES:
            abort(404)
        return send_from_directory(frontend, path)

    return app
