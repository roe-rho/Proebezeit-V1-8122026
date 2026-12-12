"""Local-only hardening (docs/03 section 4, DECISION_LOG B12, B28).

- Host header must be 127.0.0.1:<port> or localhost:<port> (DNS-rebinding guard).
- A random token per launch is set as an HttpOnly, SameSite=Strict cookie on the page; every /api call
  must carry it.
- SameSite does not separate ports: a page on http://127.0.0.1:8080 is "same-site" with this app and
  its form posts would carry the cookie. So every state-changing /api request must also send the
  custom header ``X-Proebezeit: 1`` (cross-origin pages cannot add it without a CORS preflight, which
  this app never answers), and Origin / Sec-Fetch-Site, when the browser sends them, must say
  same-origin.
- Request bodies: uploads up to 10 MB on the upload route, 64 KB everywhere else.
- Strict CSP (self only, no inline code), no framing, no sniffing, no referrer, no caching, browser
  features off, cross-origin isolation headers.
"""

from __future__ import annotations

import secrets
from typing import Any

from flask import Flask, Response, abort, request

COOKIE = "pz_token"
HEADER = "X-Proebezeit"
MAX_UPLOAD = 10 * 1024 * 1024 + 64 * 1024  # file limit + multipart overhead
MAX_JSON = 64 * 1024
UPLOAD_PATHS = ("/api/intake/cv",)
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)
PERMISSIONS = (
    "camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=(), bluetooth=(), "
    "interest-cohort=()"
)


def install(app: Flask, port: int) -> str:
    token = secrets.token_urlsafe(32)
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    allowed_origins = {f"http://{h}" for h in allowed_hosts}

    @app.before_request
    def _guard() -> Any:
        if request.host not in allowed_hosts:
            abort(421)
        if not request.path.startswith("/api/"):
            return None
        if not secrets.compare_digest(request.cookies.get(COOKIE, ""), token):
            abort(403)
        if request.method in SAFE_METHODS:
            return None
        if request.headers.get(HEADER) != "1":
            abort(403)
        origin = request.headers.get("Origin")
        if origin is not None and origin not in allowed_origins:
            abort(403)
        site = request.headers.get("Sec-Fetch-Site")
        if site is not None and site != "same-origin":
            abort(403)
        length = request.content_length or 0
        if request.path not in UPLOAD_PATHS and length > MAX_JSON:
            abort(413)
        return None

    @app.after_request
    def _headers(resp: Response) -> Response:
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        resp.headers["Permissions-Policy"] = PERMISSIONS
        resp.headers["Cache-Control"] = "no-store"
        resp.headers.pop("Server", None)
        return resp

    return token
