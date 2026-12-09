"""Run file for the board lab: press Run (the play button) in VS Code on this file, or run
``python run_board_lab.py``. Starts the local server on 127.0.0.1:5173 and opens the browser.

Needs the project venv as interpreter (VS Code: "Python: Select Interpreter" -> .venv).
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from proebezeit.__main__ import main
except ModuleNotFoundError:  # not installed with `pip install -e .`: use the src folder directly
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from proebezeit.__main__ import main

if __name__ == "__main__":
    main()
