"""``python -m proebezeit`` - start the board lab on http://127.0.0.1:5173 (local only) and open
it in the default browser (``--no-browser`` to skip)."""

from __future__ import annotations

import argparse
import socket
import threading
import webbrowser

from proebezeit.app import DEFAULT_PORT, create_app


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="proebezeit")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    a = ap.parse_args(argv)
    url = f"http://127.0.0.1:{a.port}/"
    if port_in_use(a.port):
        # a board lab (or something else) already listens here: just show it
        print(
            f"Port {a.port} is already in use - opening {url} (stop the other process to restart)."
        )
        if not a.no_browser:
            webbrowser.open(url)
        return
    app = create_app(port=a.port)
    print(f"Proebezeit board lab: {url}  (Ctrl+C stops it)")
    if not a.no_browser:
        threading.Timer(0.8, webbrowser.open, args=(url,)).start()
    app.run(host="127.0.0.1", port=a.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
