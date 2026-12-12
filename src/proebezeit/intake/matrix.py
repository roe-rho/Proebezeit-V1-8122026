"""Confirmed entries -> ``ProfileMatrix`` and stage months (docs/03 section 8, DECISION_LOG D5-D7,
D22, D23, B24). Integers and ``Fraction`` only; absolute dates do not leave this module.

Items are role categories (``rc_*``) until the ESCO database is imported (B24); the keys then become
ESCO occupation URIs through ``role_category_esco`` without changing any formula here.

- months[c]      = size of the union of the month sets of confirmed job entries of category c whose
                   category is verified (overlaps counted once, G4).
- recency[c]     = months from the last month in c to the reference month (0 if ongoing).
- evidence[c]    = 2 (a dated, confirmed job: only those count), 3 if a confirmed education/certificate entry
                   names a keyword of c (D22). Skills lists never raise evidence; undated jobs
                   and skills lists go to ``unverified`` (labels only).
- corroboration  = number of confirmed entries whose text names a keyword of c.
- variety        = number of categories with months > 0 and HHI = sum (m_i / M)^2 in ppm, rounded half
                   up (D23).
- stage months   = union of months of verified job entries whose category maps to the stage
                   (``role_stage_map``). Unverified categories never reach a stage (C4).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction

from proebezeit.intake import catalog
from proebezeit.intake.dates import YM, month_set
from proebezeit.intake.verifier import cited_text
from proebezeit.models.intake import EntryStatus, EntryType, Line, ProposedEntry
from proebezeit.models.worker_input import ItemMetrics, ProfileMatrix


def _counted_jobs(entries: Sequence[ProposedEntry]) -> list[ProposedEntry]:
    return [
        e for e in entries
        if e.status is EntryStatus.CONFIRMED and e.entry_type is EntryType.JOB
        and e.category_verified and e.role_category_id and e.start_ym and e.end_ym
    ]  # fmt: skip


def entry_text(e: ProposedEntry, lines: Mapping[int, Line]) -> str:
    return cited_text(lines, (e.line_start, e.line_end))


def hhi_ppm(months: Sequence[int]) -> int:
    total = sum(months)
    if total == 0:
        return 0
    hhi = sum(Fraction(m, total) ** 2 for m in months)
    return int(hhi * 1_000_000 + Fraction(1, 2))  # floor(x + 1/2) = round half up


def category_months(entries: Sequence[ProposedEntry]) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    for e in _counted_jobs(entries):
        assert e.start_ym and e.end_ym and e.role_category_id
        out.setdefault(e.role_category_id, set()).update(month_set(e.start_ym, e.end_ym))
    return out


def stage_months(entries: Sequence[ProposedEntry]) -> dict[str, int]:
    by_stage: dict[str, set[int]] = {}
    for cat_id, months in category_months(entries).items():
        for stage in catalog.by_id()[cat_id].stages:
            by_stage.setdefault(stage, set()).update(months)
    return {s: len(m) for s, m in sorted(by_stage.items())}


def build(
    entries: Sequence[ProposedEntry], lines: Mapping[int, Line], reference: YM
) -> ProfileMatrix:
    ref_index = reference[0] * 12 + reference[1] - 1
    confirmed = [e for e in entries if e.status is EntryStatus.CONFIRMED]
    cm = category_months(entries)
    occupations: dict[str, ItemMetrics] = {}
    for cat_id in sorted(cm):
        months = cm[cat_id]
        recency = max(0, ref_index - max(months))
        evidence = 2
        corroboration = 0
        for e in confirmed:
            text = entry_text(e, lines)
            if catalog.keyword_hit(cat_id, text) is None:
                continue
            corroboration += 1
            if e.entry_type in (EntryType.EDUCATION, EntryType.CERTIFICATE):
                evidence = 3
        occupations[cat_id] = ItemMetrics(
            months=len(months), recency_months=recency, evidence_level=evidence,
            corroboration_count=corroboration,
        )  # fmt: skip
    unverified = sorted(
        {
            f"category:{e.role_category_id}"
            for e in confirmed
            if e.entry_type is EntryType.JOB and e.role_category_id and not e.category_verified
        }
        | {
            f"undated:{e.entry_id}"
            for e in confirmed
            if e.entry_type is EntryType.JOB and not e.months
        }
        | {f"skills_list:{e.entry_id}" for e in confirmed if e.entry_type is EntryType.SKILLS_LIST}
    )
    month_counts = [m.months for m in occupations.values() if m.months > 0]
    return ProfileMatrix(
        occupations=occupations, skills={}, variety_count=len(month_counts),
        variety_hhi_ppm=hhi_ppm(month_counts), unverified=tuple(unverified),
    )  # fmt: skip
