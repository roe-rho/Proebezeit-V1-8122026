"""Local-only hardening (docs/03 section 4).

- Host header must be 127.0.0.1:<port> or localhost:<port> (DNS-rebinding guard).
- A random token per launch is set as an HttpOnly, SameSite=Strict cookie on the page; every /api call
  must carry it. Other local pages or sites cannot read or send it cross-site.
- Strict CSP (self only), no framing, no sniffing, no referrer.
"""

from __future__ import annotations

import secrets
from typing import Any

from flask import Flask, Response, abort, request

COOKIE = "pz_token"
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)


def install(app: Flask, port: int) -> str:
    token = secrets.token_urlsafe(32)
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @app.before_request
    def _guard() -> Any:
        if request.host not in allowed_hosts:
            abort(421)
        if request.path.startswith("/api/") and not secrets.compare_digest(
            request.cookies.get(COOKIE, ""), token
        ):
            abort(403)
        return None

    @app.after_request
    def _headers(resp: Response) -> Response:
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    return token
