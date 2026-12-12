"""Rule-based segmentation: headings -> sections, date anchors -> entries (docs/02 B1 "Segmenter").

No model is involved, so every arm of the evaluation sees the same entries (docs/07 section 1).

1. A heading is a short line whose case-folded text (without trailing ":" and decoration) is in the
   heading lexicon, or starts with a lexicon heading and is written in capitals.
2. Inside experience, education, certificates, projects and "other" sections, lines are grouped into
   blocks at blank lines. A block entry starts at each line with a date ("anchor"). The first anchor
   of a block owns the lines above it; a later anchor whose line is only a date takes up to two
   plain (non-bullet) lines above it as its title lines.
3. A block without an anchor joins the entry before it in the same section, else becomes an undated
   entry the reviewer has to decide on.
4. Skills and languages sections become one ``skills_list`` entry each (never months); header and
   personal sections give no entries, and their lines are flagged personal (never stored, never sent
   to the model).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache

from proebezeit.data import tables
from proebezeit.intake.dates import date_only, has_date
from proebezeit.models.intake import Line, LineFlag, Section, Transcript

_DECOR = re.compile(r"^[\s\-–—_=*•·#|:]+|[\s\-–—_=*•·#|:]+$")
_BULLET = re.compile(r"^\s*(?:[-–—•·*▪◦►✓]|\d{1,2}[.)])\s+")
ENTRY_SECTIONS: frozenset[Section] = frozenset(
    {"experience", "education", "certificates", "projects", "other"}
)
LIST_SECTIONS: frozenset[Section] = frozenset({"skills", "languages"})


@dataclass(frozen=True)
class Segment:
    line_start: int
    line_end: int
    section: Section


@cache
def _lexicon() -> dict[str, Section]:
    return {r["heading"]: r["section"] for r in tables.load("heading_lexicon")}  # type: ignore[misc]


def heading_section(text: str) -> Section | None:
    words = text.split()
    if not words or len(words) > 5 or has_date(text):
        return None
    key = _DECOR.sub("", text).casefold()
    lex = _lexicon()
    if key in lex:
        return lex[key]
    letters = [c for c in text if c.isalpha()]
    if letters and all(c.isupper() for c in letters) and len(letters) >= 4:
        for h, sec in lex.items():
            if key.startswith(h):
                return sec
        return "other"
    return None


def is_bullet(text: str) -> bool:
    return bool(_BULLET.match(text))


def assign_sections(t: Transcript) -> Transcript:
    section: Section = "header"
    out: list[Line] = []
    for ln in t.lines:
        sec = None if ln.withheld else heading_section(ln.text)
        flags = ln.flags
        if sec is not None:
            section = sec
            flags = (*flags, LineFlag.HEADING)
        elif section in ("header", "personal") and LineFlag.PERSONAL not in flags:
            flags = (*flags, LineFlag.PERSONAL)
        out.append(ln.model_copy(update={"section": section, "flags": flags}))
    return t.model_copy(update={"lines": tuple(out)})


def _blocks(lines: list[Line]) -> list[list[Line]]:
    blocks: list[list[Line]] = []
    for ln in lines:
        if not blocks or ln.gap_before:
            blocks.append([ln])
        else:
            blocks[-1].append(ln)
    return blocks


def _split_block(block: list[Line]) -> list[tuple[int, int]]:
    """(first, last) line numbers of the entries in one block; [] when the block has no anchor."""
    anchors = [i for i, ln in enumerate(block) if not ln.withheld and has_date(ln.text)]
    if not anchors:
        return []
    starts = [0]
    for prev, a in zip(anchors, anchors[1:], strict=False):
        s = a
        if date_only(block[a].text):
            while (
                s - 1 > prev
                and a - (s - 1) <= 2
                and not is_bullet(block[s - 1].text)
                and not block[s - 1].withheld
            ):
                s -= 1
        starts.append(s)
    ends = [s - 1 for s in starts[1:]] + [len(block) - 1]
    return [(block[s].n, block[e].n) for s, e in zip(starts, ends, strict=True)]


def segment(t: Transcript) -> list[Segment]:
    """``t`` must already carry sections (``assign_sections``)."""
    by_section: list[tuple[Section, list[Line]]] = []
    for ln in t.lines:
        if LineFlag.HEADING in ln.flags:
            by_section.append((ln.section, []))
            continue
        if not by_section or by_section[-1][0] != ln.section:
            by_section.append((ln.section, []))
        by_section[-1][1].append(ln)
    out: list[Segment] = []
    for section, lines in by_section:
        visible = [ln for ln in lines if not ln.withheld]
        if not visible:
            continue
        if section in LIST_SECTIONS:
            out.append(Segment(visible[0].n, visible[-1].n, section))
            continue
        if section not in ENTRY_SECTIONS:
            continue
        current: list[Segment] = []
        for block in _blocks(lines):
            parts = _split_block(block)
            if parts:
                current.extend(Segment(a, b, section) for a, b in parts)
            elif current:
                last = current[-1]
                current[-1] = Segment(last.line_start, block[-1].n, section)
            elif any(not ln.withheld for ln in block):
                current.append(Segment(block[0].n, block[-1].n, section))
        out.extend(current)
    return out
