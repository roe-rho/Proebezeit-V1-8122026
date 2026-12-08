"""Streaming CSV: one flat row per run, written as it finishes (docs/03 RunRow, export rules).

- Floats are written with ``repr`` (round-trips exactly).
- Text cells that start with = + - @ TAB CR get a leading apostrophe (formula injection guard).
- Per-stage dicts are flattened to ``util__<stage_id>`` / ``s_up__<stage_id>`` columns.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Mapping, Sequence
from typing import IO, Any

from proebezeit.models.sim import RunMetrics

RUN_FIELDS: tuple[str, ...] = (
    "outcome", "makespan_h", "cards_done", "throughput_per_h",
    "lead_p50", "lead_p85", "lead_p95", "cycle_p50", "cycle_p85", "cycle_p95",
    "avg_wip", "flow_eff", "s_up", "freeze_h", "d_cfd", "rework_count", "block_h",
    "littles_law_err", "dcfd_check_err", "events",
)  # fmt: skip
_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, int):
        return str(value)
    text = str(value)
    if text.startswith(_DANGEROUS):
        return "'" + text
    return text


def header(
    stage_ids: Sequence[str], lead: Sequence[str] = ("experiment_id", "arm_id")
) -> list[str]:
    return [
        *lead, "run_index", "seed", *RUN_FIELDS,
        *(f"util__{s}" for s in stage_ids), *(f"s_up__{s}" for s in stage_ids),
    ]  # fmt: skip


def row(m: RunMetrics, run_index: int, stage_ids: Sequence[str], lead: Sequence[Any]) -> list[str]:
    d = m.model_dump()
    cells: list[Any] = [*lead, run_index, m.seed, *(d[f] for f in RUN_FIELDS)]
    cells += [m.stage_util.get(s, float("nan")) for s in stage_ids]
    cells += [m.stage_s_up.get(s, float("nan")) for s in stage_ids]
    return [safe_cell(c) for c in cells]


class CsvSink:
    """Append rows to an open text stream; ``flush`` after each row so partial files are readable."""

    def __init__(self, stream: IO[str], stage_ids: Sequence[str]) -> None:
        self.stream = stream
        self.stage_ids = tuple(stage_ids)
        self.writer = csv.writer(stream, lineterminator="\n")
        self.writer.writerow(header(self.stage_ids))
        self.rows = 0

    def write(self, experiment_id: str, arm: str, run_index: int, m: RunMetrics) -> None:
        self.writer.writerow(row(m, run_index, self.stage_ids, (experiment_id, arm)))
        self.stream.flush()
        self.rows += 1


def table_csv(columns: Sequence[str], rows: Iterable[Mapping[str, Any]]) -> str:
    """Small generic exporter (frames, summaries) with the same cell rules."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([safe_cell(c) for c in columns])
    for r in rows:
        w.writerow([safe_cell(r.get(c, "")) for c in columns])
    return buf.getvalue()
