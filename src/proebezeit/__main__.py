"""``python -m proebezeit`` - start the board lab on http://127.0.0.1:5173 (local only)."""

from __future__ import annotations

import argparse

from proebezeit.app import DEFAULT_PORT, create_app


def main() -> None:
    ap = argparse.ArgumentParser(prog="proebezeit")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    a = ap.parse_args()
    app = create_app(port=a.port)
    print(f"Proebezeit board lab: http://127.0.0.1:{a.port}")
    app.run(host="127.0.0.1", port=a.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
