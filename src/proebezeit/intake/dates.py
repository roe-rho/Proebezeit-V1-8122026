"""Date ranges in German and English CVs -> (year, month) pairs and inclusive month counts.

Rules (DECISION_LOG D7, G1-G3, docs/03 section 8):
- Formats: MM/YYYY, MM.YYYY, MM-YYYY, YYYY-MM, YYYY/MM, month names de/en (with or without a dot),
  year only. Ongoing: "heute", "bis heute", "present", "current", "now", "today", "aktuell",
  "laufend", "dato", or "seit/since <date>" without an end.
- Year-only start = January, year-only end = December.
- Months are whole calendar months, inclusive of start and end (03/2021-11/2026 = 69).
- An end after the reference month is clipped to it; a start after the end is ``E_DATE_ORDER``.
All arithmetic is on integers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

YM = tuple[int, int]

_MONTHS: dict[str, int] = {}
for _num, _names in enumerate(
    (
        ("jan", "januar", "january", "jänner", "jaenner"),
        ("feb", "februar", "february"),
        ("mar", "mär", "maer", "mrz", "märz", "maerz", "march"),
        ("apr", "april"),
        ("mai", "may"),
        ("jun", "juni", "june"),
        ("jul", "juli", "july"),
        ("aug", "august"),
        ("sep", "sept", "september"),
        ("okt", "oct", "oktober", "october"),
        ("nov", "november"),
        ("dez", "dec", "dezember", "december"),
    ),
    start=1,
):
    for _n in _names:
        _MONTHS[_n] = _num

_MONTH_ALT = "|".join(sorted((re.escape(k) for k in _MONTHS), key=len, reverse=True))
_YEAR = r"(?:19[5-9]\d|20[0-4]\d)"

# Order matters: the first pattern that matches at a position wins.
_TOKEN = re.compile(
    rf"""
    (?P<mname>(?<![a-zäöü])(?:{_MONTH_ALT})\.?)\s*(?P<y1>{_YEAR})(?!\d)   # März 2021, Mar. 2021
  | (?<!\d)(?P<y2>{_YEAR})\s*[-/]\s*(?P<m2>0[1-9]|1[0-2])(?![\d.])       # 2021-03, 2021/03
  | (?<![\d.])(?P<m1>0?[1-9]|1[0-2])\s*[/.\-]\s*(?P<y3>{_YEAR})(?!\d)    # 03/2021, 3.2021
  | (?<![\d./-])(?P<y4>{_YEAR})(?![\d])                                  # 2017
  | (?P<ongoing>(?<![a-zäöü])(?:bis\s+heute|bis\s+dato|heute|present|current|now|today|aktuell|laufend|ongoing)(?![a-zäöü]))
    """,
    re.IGNORECASE | re.VERBOSE,
)
_SINCE = re.compile(r"(?<![a-zäöü])(?:seit|since|ab)(?![a-zäöü])", re.IGNORECASE)


@dataclass(frozen=True)
class DateRange:
    start: YM | None
    end: YM | None
    ongoing: bool
    year_only: bool
    clipped: bool
    months: int | None
    error: str | None  # None, "E_DATE_PARSE" or "E_DATE_ORDER"


def _ym_index(ym: YM) -> int:
    return ym[0] * 12 + (ym[1] - 1)


def months_inclusive(start: YM, end: YM) -> int:
    """Whole calendar months, both ends counted. Raises if end < start."""
    n = _ym_index(end) - _ym_index(start) + 1
    if n < 1:
        raise ValueError("end before start")
    return n


def month_set(start: YM, end: YM) -> range:
    """Month indices (year*12 + month-1) covered by [start, end]."""
    return range(_ym_index(start), _ym_index(end) + 1)


def months_between(earlier: YM, later: YM) -> int:
    """Months from ``earlier`` to ``later`` (0 when equal), never negative."""
    return max(0, _ym_index(later) - _ym_index(earlier))


@dataclass(frozen=True)
class _Tok:
    kind: str  # "date" or "ongoing"
    ym: YM | None
    year_only: bool
    pos: int


def tokens(text: str) -> list[_Tok]:
    out: list[_Tok] = []
    for m in _TOKEN.finditer(text):
        g = m.groupdict()
        if g["ongoing"]:
            out.append(_Tok("ongoing", None, False, m.start()))
        elif g["mname"]:
            name = g["mname"].rstrip(".").casefold()
            out.append(_Tok("date", (int(g["y1"]), _MONTHS[name]), False, m.start()))
        elif g["y2"]:
            out.append(_Tok("date", (int(g["y2"]), int(g["m2"])), False, m.start()))
        elif g["m1"]:
            out.append(_Tok("date", (int(g["y3"]), int(g["m1"])), False, m.start()))
        else:
            out.append(_Tok("date", (int(g["y4"]), 1), True, m.start()))
    return out


def has_date(text: str) -> bool:
    return any(t.kind == "date" for t in tokens(text))


def non_date_words(text: str) -> list[str]:
    """Words with at least two letters that remain after removing dates, "seit/since" and range
    separators: "03/2021 – heute" has none, "09/2018 – 02/2021 QA-Tester" has ["QA-Tester"]."""
    rest = _SINCE.sub(" ", _TOKEN.sub(" ", text))
    rest = re.sub(r"(?<![a-zäöüß])(?:bis|to|until)(?![a-zäöüß])", " ", rest, flags=re.IGNORECASE)
    return [w for w in re.split(r"[\s,;|()]+", rest) if sum(c.isalpha() for c in w) >= 2]


def date_only(text: str) -> bool:
    """True when the line holds a date and nothing else that reads like a word."""
    return has_date(text) and not non_date_words(text)


def parse_range(text: str, reference: YM) -> DateRange:
    toks = tokens(text)
    dates = [t for t in toks if t.kind == "date"]
    if not dates:
        return DateRange(None, None, False, False, False, None, "E_DATE_PARSE")
    first = dates[0]
    assert first.ym is not None
    start: YM = first.ym
    year_only = first.year_only
    after_first = [t for t in toks if t.pos > first.pos]
    since = _SINCE.search(text[: first.pos]) is not None
    ongoing = any(t.kind == "ongoing" for t in after_first) or (since and len(dates) == 1)
    if ongoing:
        end: YM = reference
    elif len(dates) >= 2:
        second = dates[1]
        assert second.ym is not None
        end = (second.ym[0], 12) if second.year_only else second.ym
        year_only = year_only or second.year_only
    else:  # a single date: one month, or one whole year when only the year is given
        end = (start[0], 12) if first.year_only else start
    clipped = False
    if _ym_index(end) > _ym_index(reference):
        end, clipped = reference, True
    if _ym_index(start) > _ym_index(end):
        return DateRange(start, end, ongoing, year_only, clipped, None, "E_DATE_ORDER")
    return DateRange(start, end, ongoing, year_only, clipped, months_inclusive(start, end), None)
