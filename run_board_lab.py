"""Run file for the board lab: press Run (the play button) in VS Code on this file, or run
``python run_board_lab.py``. Starts the local server on 127.0.0.1:5173 and opens the browser.

It works with whatever Python VS Code happens to use: if that is not the project's ``.venv``, the
script restarts itself with ``.venv`` (and creates or repairs ``.venv`` first if needed).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
VENV_PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
NEEDED = ("flask", "simpy", "pydantic", "numpy", "proebezeit")
# All subprocess calls below run fixed paths (this project's .venv and this file), never user input.


def in_project_venv() -> bool:
    try:
        return Path(sys.prefix).resolve() == VENV.resolve()
    except OSError:
        return False


def missing_modules() -> list[str]:
    code = (
        "import importlib.util, sys; "
        f"print(','.join(m for m in {NEEDED!r} if importlib.util.find_spec(m) is None))"
    )
    out = subprocess.run(  # noqa: S603
        [str(VENV_PY), "-c", code], capture_output=True, text=True, check=False
    )
    return [m for m in out.stdout.strip().split(",") if m] if out.returncode == 0 else list(NEEDED)


def install() -> None:
    print("Installing the board lab into .venv (first run only, takes a minute) ...", flush=True)
    cmd = [
        str(VENV_PY),
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "-q",
        "-e",
        str(ROOT),
    ]
    subprocess.check_call(cmd)  # noqa: S603


def ensure_venv() -> None:
    if not VENV_PY.exists():
        print(f"No .venv yet - creating it with {sys.executable} ...", flush=True)
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])  # noqa: S603
        install()
    elif missing_modules():
        print(f".venv is missing: {', '.join(missing_modules())}", flush=True)
        install()


def main() -> int:
    if not in_project_venv():
        ensure_venv()
        print(f"Using {VENV_PY}", flush=True)
        try:
            cmd = [str(VENV_PY), str(Path(__file__).resolve()), *sys.argv[1:]]
            return subprocess.call(cmd, cwd=str(ROOT))  # noqa: S603
        except KeyboardInterrupt:
            return 0
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT / "src"))  # works even if the editable install is missing
    from proebezeit.__main__ import main as run

    try:
        run(sys.argv[1:])
    except KeyboardInterrupt:
        print("Board lab stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
