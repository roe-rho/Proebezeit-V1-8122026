"""File gate (docs/02 B1, D15): decide from the bytes, not the name, what a file is and whether it may
be read. Runs before any parser sees the file; a rejected file is never stored.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass
from typing import Literal

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 5
IMG_MIN, IMG_MAX = 1000, 8000

Kind = Literal["pdf", "png", "jpeg", "text"]
_EXT: dict[Kind, tuple[str, ...]] = {
    "pdf": (".pdf",),
    "png": (".png",),
    "jpeg": (".jpg", ".jpeg"),
    "text": (".txt",),
}
# Active or hidden content we refuse to parse at all (names may be hex-escaped: /J#61vaScript).
_ACTIVE = (b"/JavaScript", b"/JS", b"/Launch", b"/EmbeddedFile", b"/OpenAction", b"/AA", b"/XFA",
           b"/RichMedia", b"/SubmitForm", b"/ImportData", b"/GoToR", b"/GoToE")  # fmt: skip


class GateError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class GateResult:
    kind: Kind
    size: int
    pixels: tuple[int, int] | None = None


def sniff(data: bytes) -> Kind | None:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    return None


def _pdf_names(data: bytes) -> bytes:
    """Undo #xx escapes in PDF names so /J#61vaScript is seen as /JavaScript."""
    return re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), data)


def _png_size(data: bytes) -> tuple[int, int]:
    if len(data) < 24 or data[12:16] != b"IHDR":
        raise GateError("E_FILE_TYPE", "broken PNG header")
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h)


def _jpeg_size(data: bytes) -> tuple[int, int]:
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg = struct.unpack(">H", data[i + 2 : i + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", data[i + 5 : i + 9])
            return int(w), int(h)
        i += 2 + seg
    raise GateError("E_FILE_TYPE", "no JPEG frame header")


def _check_text(data: bytes) -> None:
    if b"\x00" in data:
        raise GateError("E_FILE_TYPE", "binary data in a text file")
    try:
        data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise GateError("E_FILE_TYPE", "text file is not UTF-8") from e


def check(data: bytes, filename: str) -> GateResult:
    """Raise ``GateError`` with a docs/02 B2 code, or return what the file is."""
    size = len(data)
    if size > MAX_BYTES:
        raise GateError("E_FILE_SIZE")
    if size == 0:
        raise GateError("E_TEXT_EMPTY")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    kind = sniff(data)
    if kind is None:
        if ext != ".txt":
            raise GateError("E_FILE_TYPE")
        _check_text(data)
        return GateResult("text", size)
    if ext not in _EXT[kind]:
        raise GateError("E_FILE_TYPE", "extension does not match the content")
    if kind == "pdf":
        names = _pdf_names(data)
        if b"/Encrypt" in names:
            raise GateError("E_PDF_ENCRYPTED")
        for token in _ACTIVE:
            # a name ends at a delimiter: /JS must not match /JSomething
            if re.search(re.escape(token) + rb"(?![A-Za-z0-9])", names):
                raise GateError("E_PDF_ACTIVE", token.decode())
        return GateResult("pdf", size)
    w, h = _png_size(data) if kind == "png" else _jpeg_size(data)
    long_side = max(w, h)
    if long_side < IMG_MIN:
        raise GateError("E_IMG_SMALL", f"{long_side}")
    if long_side > IMG_MAX:
        raise GateError("E_IMG_LARGE", f"{long_side}")
    return GateResult(kind, size, (w, h))
