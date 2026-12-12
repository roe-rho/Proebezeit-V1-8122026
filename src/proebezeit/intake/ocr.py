"""Image CVs -> text with the Tesseract command-line tool, if it is installed (docs/02 B1 "OCR").

Tesseract runs as a local process on stdin/stdout: the image is never written to disk. When the
binary is missing, image uploads are refused with ``E_OCR_UNAVAILABLE`` (B25) and PDFs with a text
layer still work.
"""

from __future__ import annotations

import shutil
import subprocess

from proebezeit.intake.gate import GateError

TIMEOUT_S = 60
ARGS = ("stdin", "stdout", "-l", "eng+deu", "--oem", "1", "--psm", "4")


def tesseract_path() -> str | None:
    return shutil.which("tesseract")


def available() -> bool:
    return tesseract_path() is not None


def image_to_text(data: bytes) -> str:
    exe = tesseract_path()
    if exe is None:
        raise GateError("E_OCR_UNAVAILABLE")
    try:
        done = subprocess.run(  # noqa: S603 - fixed argument list, no shell, binary from PATH
            [exe, *ARGS], input=data, capture_output=True, timeout=TIMEOUT_S, check=False
        )
    except subprocess.TimeoutExpired as e:
        raise GateError("E_OCR_TIMEOUT") from e
    if done.returncode != 0:
        raise GateError("E_TEXT_EMPTY", "OCR failed")
    return done.stdout.decode("utf-8", errors="replace")
