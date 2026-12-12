"""Python checks after the extractor (docs/02 B1 "Verifier", DECISION_LOG G1-G5).

The extractor only points; Python reads. Every pointer must lie inside the entry and on a visible
line, the title must contain words (not only a date), dates are re-parsed from the cited lines by
regex, and a category is *verified* only when one of its keywords occurs in the title lines.
"""

from __future__ import annotations

from collections.abc import Mapping

from proebezeit.intake import catalog
from proebezeit.intake.dates import YM, non_date_words, parse_range
from proebezeit.models.intake import (
    Check,
    EmploymentType,
    EntryType,
    Line,
    Origin,
    PointerOutput,
    ProposedEntry,
    Section,
)

Pair = tuple[int, int] | None


def _pair(p: tuple[int, int]) -> Pair:
    return None if p == (0, 0) else p


def cited_text(lines: Mapping[int, Line], pair: Pair) -> str:
    if pair is None:
        return ""
    return " ".join(lines[n].text for n in range(pair[0], pair[1] + 1) if n in lines)


def build_entry(
    *,
    entry_id: str,
    line_start: int,
    line_end: int,
    section: Section,
    lines: Mapping[int, Line],
    reference: YM,
    entry_type: EntryType,
    employment_type: EmploymentType,
    title_lines: Pair,
    employer_lines: Pair,
    date_lines: Pair,
    role_category_id: str | None,
    origin: Origin,
    edited: bool = False,
    date_text: str | None = None,
    category_text: str | None = None,
) -> ProposedEntry:
    """Run every check and return the entry with its check marks and error codes.

    ``date_text`` / ``category_text`` replace the cited lines when the reviewer highlighted a part of
    a line (the server sliced it from the transcript, the browser sent offsets only)."""
    errors: list[str] = []
    warnings: list[str] = []

    def inside(p: Pair) -> bool:
        if p is None:
            return True
        a, b = p
        return line_start <= a <= b <= line_end and all(
            n in lines and not lines[n].withheld for n in range(a, b + 1)
        )

    lines_ok = all(inside(p) for p in (title_lines, employer_lines, date_lines))
    if not lines_ok:
        errors.append("E_VERIFY_RANGE")

    title = cited_text(lines, title_lines) if lines_ok else ""
    quote_ok = bool(non_date_words(title))
    if not quote_ok and entry_type is not EntryType.SKILLS_LIST:
        errors.append("E_VERIFY_QUOTE")

    start = end = None
    months = None
    ongoing = year_only = clipped = False
    dates_ok = False
    dtext = date_text if date_text is not None else cited_text(lines, date_lines)
    if lines_ok and dtext:
        rng = parse_range(dtext, reference)
        start, end, ongoing, year_only, clipped = (
            rng.start, rng.end, rng.ongoing, rng.year_only, rng.clipped,
        )  # fmt: skip
        if rng.error:
            errors.append(rng.error)
        else:
            dates_ok, months = True, rng.months
            if year_only:
                warnings.append("W_YEAR_ONLY")
            if clipped:
                warnings.append("W_CLIPPED")
    elif entry_type is EntryType.JOB:
        errors.append("E_DATE_PARSE")

    if role_category_id == catalog.NONE:
        role_category_id = None
    in_db = role_category_id is None or role_category_id in catalog.by_id()
    if not in_db:
        errors.append("E_VERIFY_RANGE")  # an id the schema cannot produce: treat as invalid output
        role_category_id = None
    ctext = category_text if category_text is not None else title
    verified = (
        role_category_id is not None and catalog.keyword_hit(role_category_id, ctext) is not None
    )
    if role_category_id is not None and not verified:
        warnings.append("E_KEYWORD")
    if entry_type is EntryType.JOB and role_category_id is None:
        warnings.append("W_NO_CATEGORY")

    checks: dict[Check, bool] = {
        "lines_exist": lines_ok, "quote_found": quote_ok, "dates_parsed": dates_ok,
        "category_in_db": in_db,
    }  # fmt: skip
    return ProposedEntry(
        entry_id=entry_id, line_start=line_start, line_end=line_end, section=section,
        entry_type=entry_type, employment_type=employment_type, title_lines=title_lines,
        employer_lines=employer_lines, date_lines=date_lines, role_category_id=role_category_id,
        category_verified=verified, start_ym=start, end_ym=end, ongoing=ongoing,
        year_only=year_only, clipped=clipped, months=months, checks=checks,
        error_codes=tuple(dict.fromkeys(errors)), warnings=tuple(dict.fromkeys(warnings)),
        origin=origin, edited=edited,
    )  # fmt: skip


def from_pointers(
    *,
    entry_id: str,
    line_start: int,
    line_end: int,
    section: Section,
    lines: Mapping[int, Line],
    reference: YM,
    out: PointerOutput,
    origin: Origin,
) -> ProposedEntry:
    return build_entry(
        entry_id=entry_id, line_start=line_start, line_end=line_end, section=section,
        lines=lines, reference=reference, entry_type=out.entry_type,
        employment_type=out.employment_type, title_lines=_pair(out.title_lines),
        employer_lines=_pair(out.employer_lines), date_lines=_pair(out.date_lines),
        role_category_id=out.role_category_id, origin=origin,
    )  # fmt: skip
