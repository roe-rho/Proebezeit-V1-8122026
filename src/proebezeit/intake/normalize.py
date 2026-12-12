"""Raw lines -> numbered ``Transcript`` (docs/02 B1 "Normalize", "Hidden text"; RV-09).

Steps: NFC, drop soft hyphens and invisible format characters (the line is flagged if any were there),
join a word hyphenated across a line break when the continuation is lower case, collapse whitespace,
number the non-empty lines from 1, flag personal lines and self-ratings.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

from proebezeit.intake.gate import GateError
from proebezeit.models.intake import Line, LineFlag, Transcript

MIN_WORDS, MAX_WORDS = 30, 2800

_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
_SUSPICIOUS = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069]")
_WS = re.compile(r"\s+")
_WORD = re.compile(r"\w+", re.UNICODE)

# Personal data (CLAUDE.md: never stored). The line is shown to the reviewer, withheld from the model.
_PERSONAL = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),  # e-mail
    re.compile(r"(?:\+|00)\d[\d\s/().-]{6,}\d"),  # international phone
    re.compile(r"(?<!\d)0\d{2,5}[\s/-]?\d{3,}[\d\s-]*"),  # national phone
    re.compile(r"\b(?:linkedin|xing|github)\.com/\S+", re.I),
    re.compile(r"\b\d{5}\s+[A-ZÄÖÜ][a-zäöüß]+"),  # German postcode + town
    re.compile(  # a label followed by a colon: "Telefon:", "Date of birth:"
        r"\b(?:geburtsdatum|geburtsort|date of birth|birth ?date|place of birth|nationalit(?:y|ät)|"
        r"staatsangehörigkeit|familienstand|marital status|religion|konfession|geschlecht|gender|"
        r"alter|age|anschrift|adresse|address|wohnort|telefon|tel|phone|mobil|mobile|handy|"
        r"e-mail|email|kontakt)\s*:",
        re.I,
    ),
    re.compile(r"\b(?:geboren am|geb\.\s*\d|born on|born in)\b", re.I),
    re.compile(r"\b[A-ZÄÖÜ][a-zäöüß]+(?:straße|strasse|str\.|weg|allee|platz|gasse)\s+\d+", re.I),
]
_SELF_RATING = [
    re.compile(r"[★☆●○◉◯■□▪▫]{2,}"),
    re.compile(r"\b\d{1,3}\s?%"),
    re.compile(
        r"\b(?:expert(?:e|in)?|experte|advanced|fortgeschritten|grundkenntnisse|basic|"
        r"verhandlungssicher|fließend|fluent|native speaker|muttersprache|sehr gute kenntnisse|"
        r"proficient)\b",
        re.I,
    ),
    re.compile(r"\b[1-5]\s?/\s?[5]\b"),
]


@dataclass(frozen=True)
class SourceLine:
    page: int
    text: str
    flags: tuple[LineFlag, ...] = ()
    gap_before: bool = False


def _mixed_script(text: str) -> bool:
    """A word that mixes Latin with Cyrillic or Greek letters (look-alike characters)."""
    for word in _WORD.findall(text):
        scripts = set()
        for ch in word:
            if ch.isalpha():
                name = unicodedata.name(ch, "")
                scripts.add(name.split(" ")[0])
        if "LATIN" in scripts and scripts & {"CYRILLIC", "GREEK"}:
            return True
    return False


def is_personal(text: str) -> bool:
    return any(p.search(text) for p in _PERSONAL)


def is_self_rating(text: str) -> bool:
    return any(p.search(text) for p in _SELF_RATING)


def clean(text: str) -> tuple[str, bool]:
    """(clean text, had suspicious invisible characters)."""
    text = unicodedata.normalize("NFC", text)
    suspicious = bool(_SUSPICIOUS.search(text))
    text = _INVISIBLE.sub("", text)
    text = text.replace(" ", " ")
    return _WS.sub(" ", text).strip(), suspicious


def dehyphenate(lines: list[SourceLine]) -> list[SourceLine]:
    out: list[SourceLine] = []
    for ln in lines:
        prev = out[-1] if out else None
        if (
            prev is not None
            and prev.text.endswith("-")
            and len(prev.text) > 1
            and prev.text[-2].isalpha()
            and ln.text[:1].islower()
            and not ln.gap_before
            and prev.flags == ln.flags
            and prev.page == ln.page
        ):
            head, _, rest = ln.text.partition(" ")
            out[-1] = SourceLine(prev.page, prev.text[:-1] + head, prev.flags, prev.gap_before)
            if rest:
                out.append(SourceLine(ln.page, rest, ln.flags, False))
            continue
        out.append(ln)
    return out


def from_text(text: str) -> list[SourceLine]:
    """Plain text (UTF-8 .txt, OCR output): blank lines become ``gap_before``."""
    out: list[SourceLine] = []
    gap = False
    page = 1
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if "\f" in raw:
            page += raw.count("\f")
            raw = raw.replace("\f", "")
            gap = True
        if not raw.strip():
            gap = True
            continue
        out.append(SourceLine(page, raw, (), gap))
        gap = False
    return out


def build(source: Iterable[SourceLine], kind: str) -> Transcript:
    lines: list[Line] = []
    pending_gap = False
    for sl in dehyphenate(list(source)):
        text, suspicious = clean(sl.text)
        if not text:
            pending_gap = True
            continue
        flags = list(sl.flags)
        if suspicious or _mixed_script(text):
            flags.append(LineFlag.UNUSUAL_CHARS)
        if is_personal(text):
            flags.append(LineFlag.PERSONAL)
        if is_self_rating(text):
            flags.append(LineFlag.SELF_RATING)
        lines.append(
            Line(
                n=len(lines) + 1, page=sl.page, text=text,
                flags=tuple(dict.fromkeys(flags)), gap_before=sl.gap_before or pending_gap,
            )
        )  # fmt: skip
        pending_gap = False
    words = sum(len(_WORD.findall(ln.text)) for ln in lines)
    if words < MIN_WORDS:
        raise GateError("E_TEXT_EMPTY", f"{words} words")
    if words > MAX_WORDS:
        raise GateError("E_TOO_LONG", f"{words} words")
    src = {"pdf": "pdf", "text": "text", "ocr": "ocr"}[kind]
    return Transcript(lines=tuple(lines), word_count=words, source=src)
