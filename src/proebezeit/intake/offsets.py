"""Browser selections arrive as UTF-16 code-unit offsets; Python strings index code points (G6)."""

from __future__ import annotations


class OffsetError(ValueError):
    """``E_OFFSET``: the highlight does not fit the line or splits a surrogate pair."""


def utf16_to_cp(text: str, offset: int) -> int:
    """Code-point index for a UTF-16 offset into ``text``. Rejects offsets inside a surrogate pair
    or past the end of the line."""
    if offset < 0:
        raise OffsetError("negative offset")
    units = 0
    for i, ch in enumerate(text):
        if units == offset:
            return i
        units += 2 if ord(ch) > 0xFFFF else 1
        if units > offset:
            raise OffsetError("offset splits a surrogate pair")
    if units == offset:
        return len(text)
    raise OffsetError("offset past the end of the line")


def slice_lines(lines: list[str], start: int, end: int) -> list[str]:
    """``lines`` are the texts of a contiguous line range; ``start`` is a UTF-16 offset into the first
    line, ``end`` an exclusive UTF-16 offset into the last. Returns the selected text per line."""
    if not lines:
        raise OffsetError("empty range")
    a = utf16_to_cp(lines[0], start)
    b = utf16_to_cp(lines[-1], end)
    if len(lines) == 1:
        if b <= a:
            raise OffsetError("empty selection")
        return [lines[0][a:b]]
    out = [lines[0][a:], *lines[1:-1], lines[-1][:b]]
    if not "".join(out).strip():
        raise OffsetError("empty selection")
    return out
