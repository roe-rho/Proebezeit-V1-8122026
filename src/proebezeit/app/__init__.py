"""Board lab web app (Application layer). Binds to 127.0.0.1 only."""

from __future__ import annotations

from pathlib import Path

from flask import Flask, Response, send_from_directory

from proebezeit.app import api, security

DEFAULT_PORT = 5173
FRONTEND = Path(__file__).resolve().parents[3] / "frontend"


def create_app(port: int = DEFAULT_PORT, frontend: Path = FRONTEND) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    app.json.sort_keys = False  # type: ignore[attr-defined]
    token = security.install(app, port)
    app.config["PZ_TOKEN"] = token
    app.register_blueprint(api.bp)

    @app.get("/")
    def index() -> Response:
        resp = send_from_directory(frontend, "index.html")
        resp.set_cookie(security.COOKIE, token, httponly=True, samesite="Strict", path="/")
        return resp

    @app.get("/<path:path>")
    def static_files(path: str) -> Response:
        return send_from_directory(frontend, path)

    return app
