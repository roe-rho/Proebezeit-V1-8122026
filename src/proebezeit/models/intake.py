"""Intake models (docs/03 section 6, adapted in DECISION_LOG B21-B27).

Personal-data zone: ``Transcript`` holds CV text and lives only in RAM. Everything else here holds
line numbers, enums, ids and integers, never CV text, so it may be cached, logged and exported.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EntryType(StrEnum):
    JOB = "job"
    EDUCATION = "education"
    CERTIFICATE = "certificate"
    PROJECT = "project"
    SKILLS_LIST = "skills_list"
    OTHER = "other"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    INTERNSHIP = "internship"
    APPRENTICESHIP = "apprenticeship"
    FREELANCE = "freelance"
    UNKNOWN = "unknown"


class LineFlag(StrEnum):
    HIDDEN_COLOR = "hidden_color"  # text colour too close to the page colour
    TINY = "tiny"  # font size below 4 pt
    OFF_PAGE = "off_page"  # outside the visible page
    UNUSUAL_CHARS = "unusual_chars"  # zero-width / bidi controls / mixed scripts in one word
    PERSONAL = "personal"  # name, contact, birth date ... never stored, never sent to the model
    SELF_RATING = "self_rating"  # "expert", stars, percentage bars: not evidence
    HEADING = "heading"


WITHHELD_FLAGS = frozenset(
    {LineFlag.HIDDEN_COLOR, LineFlag.TINY, LineFlag.OFF_PAGE, LineFlag.PERSONAL}
)
"""Lines with any of these flags are never sent to the model (B23)."""


Section = Literal[
    "header", "experience", "education", "skills", "certificates", "projects", "languages",
    "personal", "other",
]  # fmt: skip


class Line(Strict):
    n: int = Field(ge=1)
    page: int = Field(ge=1)
    text: str
    flags: tuple[LineFlag, ...] = ()
    section: Section = "header"
    gap_before: bool = False  # a blank line (or large vertical gap) precedes this line

    @property
    def withheld(self) -> bool:
        return any(f in WITHHELD_FLAGS for f in self.flags)


class Transcript(Strict):
    """CV text, numbered. RAM only: never cached, logged or written to disk."""

    lines: tuple[Line, ...]
    word_count: int = Field(ge=0)
    source: Literal["pdf", "text", "ocr"]


# --- model output (the ONLY thing the model may return) -------------------------------------------
class PointerOutput(Strict):
    """Line pointers + enums. ``[0, 0]`` means "not in this entry". No free text at all."""

    title_lines: tuple[int, int]
    employer_lines: tuple[int, int]
    date_lines: tuple[int, int]
    entry_type: EntryType
    employment_type: EmploymentType
    role_category_id: str  # "none" or an id from role_category


# --- after Python ---------------------------------------------------------------------------------
class EntryStatus(StrEnum):
    PROPOSED = "proposed"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


Check = Literal["lines_exist", "quote_found", "dates_parsed", "category_in_db"]
Origin = Literal["model", "rules", "reviewer"]


class ProposedEntry(Strict):
    entry_id: str = Field(pattern=r"^e[0-9]{2}$")
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    section: Section
    entry_type: EntryType
    employment_type: EmploymentType
    title_lines: tuple[int, int] | None
    employer_lines: tuple[int, int] | None
    date_lines: tuple[int, int] | None
    role_category_id: str | None
    category_verified: bool
    start_ym: tuple[int, int] | None  # (year, month), dropped when the profile is sealed
    end_ym: tuple[int, int] | None
    ongoing: bool
    year_only: bool
    clipped: bool  # end after the reference date, clipped to it
    months: int | None = Field(default=None, ge=1)
    checks: dict[Check, bool]
    error_codes: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    origin: Origin
    edited: bool = False  # the reviewer changed something the extractor proposed
    status: EntryStatus = EntryStatus.PROPOSED

    @property
    def blocking(self) -> tuple[str, ...]:
        return tuple(c for c in self.error_codes if c in BLOCKING_CODES)


BLOCKING_CODES = frozenset({"E_VERIFY_RANGE", "E_VERIFY_QUOTE", "E_DATE_PARSE", "E_DATE_ORDER"})


class Highlight(Strict):
    """A reviewer's marker stroke: offsets into the transcript only, never text (M2)."""

    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    start_utf16: int = Field(ge=0, le=10_000)  # offset in line_start
    end_utf16: int = Field(ge=0, le=10_000)  # offset in line_end (exclusive)


class FixRequest(Strict):
    field: Literal["title", "employer", "dates", "whole_entry"]
    highlight: Highlight
    role_category_id: str | None = None  # pen used for the stroke (title only)


class NewEntryRequest(Strict):
    highlight: Highlight
    entry_type: EntryType = EntryType.JOB
    role_category_id: str | None = None


class EntryAction(Strict):
    action: Literal["confirm", "reject", "reopen", "change_type", "change_category",
                    "change_employment"]  # fmt: skip
    entry_type: EntryType | None = None
    role_category_id: str | None = None
    employment_type: EmploymentType | None = None
