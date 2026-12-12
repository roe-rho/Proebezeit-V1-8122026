"""PDF text layer -> raw lines with layout flags (docs/02 B1 "Text", "Hidden text").

pdfplumber (MIT, on pdfminer.six) gives every word with its box, font size and fill colour. Words are
grouped into lines by baseline; a two-column page is split at an empty vertical gutter and read column
by column (left first). A word whose colour is almost the page colour, whose font is below 4 pt or
whose box is outside the page is flagged; flagged words form their own line so the flag never hides a
visible neighbour.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import pdfplumber

from proebezeit.intake.gate import MAX_PAGES, GateError
from proebezeit.models.intake import LineFlag

TINY_PT = 4.0
HIDDEN_CONTRAST = 1.5  # WCAG contrast ratio against the white page below which text is "hidden"
LINE_TOL = 3.0  # points: words whose tops differ by less are on one line
GAP_FACTOR = 1.5  # a step larger than this x the median line spacing counts as a blank line


@dataclass(frozen=True)
class RawLine:
    page: int
    text: str
    flags: tuple[LineFlag, ...]
    gap_before: bool


def _luminance(color: Any) -> float | None:
    """Relative luminance (WCAG 2.x) of a pdfminer fill colour; None if unknown (pattern etc.)."""
    if color is None:
        return 0.0  # default fill is black
    if isinstance(color, int | float):
        color = (color,)
    if not isinstance(color, Sequence) or not all(isinstance(c, int | float) for c in color):
        return None
    c = [float(x) for x in color]
    if len(c) == 1:
        rgb = [c[0]] * 3
    elif len(c) == 3:
        rgb = c
    elif len(c) == 4:  # CMYK -> RGB (naive, enough for a contrast threshold)
        k = c[3]
        rgb = [(1 - c[0]) * (1 - k), (1 - c[1]) * (1 - k), (1 - c[2]) * (1 - k)]
    else:
        return None

    def lin(v: float) -> float:
        v = min(1.0, max(0.0, v))
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_on_white(color: Any) -> float | None:
    lum = _luminance(color)
    return None if lum is None else 1.05 / (lum + 0.05)


def word_flags(w: dict[str, Any], width: float, height: float) -> tuple[LineFlag, ...]:
    flags: list[LineFlag] = []
    ratio = contrast_on_white(w.get("non_stroking_color"))
    if ratio is not None and ratio < HIDDEN_CONTRAST:
        flags.append(LineFlag.HIDDEN_COLOR)
    if float(w.get("size", 12.0)) < TINY_PT:
        flags.append(LineFlag.TINY)
    if w["x1"] <= 0 or w["x0"] >= width or w["bottom"] <= 0 or w["top"] >= height:
        flags.append(LineFlag.OFF_PAGE)
    return tuple(flags)


def find_gutter(words: list[dict[str, Any]], width: float) -> float | None:
    """x of an empty vertical band between 25 % and 75 % of the page that splits the words into two
    columns with at least 15 % of the words each, or None for a one-column page."""
    if len(words) < 20:
        return None
    best: tuple[int, float] | None = None
    x = width * 0.25
    while x <= width * 0.75:
        if not any(w["x0"] < x < w["x1"] for w in words):
            left = sum(1 for w in words if w["x1"] <= x)
            right = len(words) - left
            if min(left, right) >= 0.15 * len(words):
                score = min(left, right)
                if best is None or score > best[0]:
                    best = (score, x)
        x += 2.0
    return None if best is None else best[1]


def _lines_of(
    words: list[dict[str, Any]], page_no: int, width: float, height: float
) -> list[RawLine]:
    rows: list[list[tuple[dict[str, Any], tuple[LineFlag, ...]]]] = []
    tops: list[float] = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        fl = word_flags(w, width, height)
        for i, t in enumerate(tops):
            if abs(t - w["top"]) < LINE_TOL and bool(rows[i][0][1]) == bool(fl):
                rows[i].append((w, fl))
                break
        else:
            tops.append(w["top"])
            rows.append([(w, fl)])
    order = sorted(range(len(rows)), key=lambda i: tops[i])
    visible = [tops[i] for i in order if not any(fl for _, fl in rows[i])]
    steps = sorted(b - a for a, b in zip(visible, visible[1:], strict=False) if b - a > LINE_TOL)
    usual = steps[len(steps) // 2] if steps else 12.0  # median line spacing of this column
    out: list[RawLine] = []
    prev_top: float | None = None
    for i in order:
        row = sorted(rows[i], key=lambda p: p[0]["x0"])
        flags = tuple(dict.fromkeys(f for _, fl in row for f in fl))
        text = " ".join(p[0]["text"] for p in row)
        if flags:  # hidden rows neither make nor break a blank line between visible rows
            out.append(RawLine(page_no, text, flags, False))
            continue
        gap = prev_top is not None and tops[i] - prev_top > GAP_FACTOR * usual
        out.append(RawLine(page_no, text, flags, gap))
        prev_top = tops[i]
    return out


def _check_catalog(pdf: Any) -> None:
    """Second look after parsing: compressed object streams can hide actions from the byte scan."""
    try:
        catalog = pdf.doc.catalog
    except Exception:  # noqa: BLE001 - a broken catalog is handled by the parser below
        return
    for key in ("OpenAction", "AA", "Names", "AcroForm"):
        if key in catalog:
            if key == "Names":
                names = catalog["Names"]
                resolved = names.resolve() if hasattr(names, "resolve") else names
                if isinstance(resolved, dict) and (
                    "JavaScript" in resolved or "EmbeddedFiles" in resolved
                ):
                    raise GateError("E_PDF_ACTIVE", "Names")
            elif key == "AcroForm":
                form = catalog["AcroForm"]
                resolved = form.resolve() if hasattr(form, "resolve") else form
                if isinstance(resolved, dict) and "XFA" in resolved:
                    raise GateError("E_PDF_ACTIVE", "XFA")
            else:
                raise GateError("E_PDF_ACTIVE", key)


def extract(data: bytes) -> list[RawLine]:
    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except Exception as e:  # noqa: BLE001 - any parser failure is one error code
        raise GateError("E_FILE_TYPE", "PDF cannot be read") from e
    with pdf:
        _check_catalog(pdf)
        if len(pdf.pages) > MAX_PAGES:
            raise GateError("E_PAGES")
        out: list[RawLine] = []
        for page_no, page in enumerate(pdf.pages, start=1):
            if page.annots and any(
                str(a.get("data", {}).get("Subtype", "")).endswith(("Widget'", "FileAttachment'"))
                for a in page.annots
            ):
                raise GateError("E_PDF_ACTIVE", "annotation")
            width, height = float(page.width), float(page.height)
            # chars outside the crop box are kept on purpose: off-page text must be flagged, not lost
            words = page.extract_words(
                extra_attrs=["size", "non_stroking_color"], keep_blank_chars=False
            )
            gutter = find_gutter([w for w in words if not word_flags(w, width, height)], width)
            if gutter is None:
                columns = [words]
            else:
                columns = [
                    [w for w in words if w["x0"] < gutter],
                    [w for w in words if w["x0"] >= gutter],
                ]
            for c, col in enumerate(columns):
                lines = _lines_of(col, page_no, width, height)
                if lines and (c > 0 or page_no > 1):
                    first = lines[0]
                    lines[0] = RawLine(first.page, first.text, first.flags, True)
                out.extend(lines)
        return out
