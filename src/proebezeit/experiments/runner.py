"""Run rotation experiments: arms x runs with shared seeds, streamed to CSV, then aggregated.

Seed of run ``i`` is ``base_seed + i`` in every arm (CRN pairing). ``processes > 1`` spreads arms over
a process pool; results are identical because every run depends only on (config, seed).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import IO

from proebezeit.experiments.aggregate import ArmResult, bottleneck, compare
from proebezeit.experiments.csv_sink import CsvSink
from proebezeit.experiments.rotation import BASELINE, Arm, rotation_arms
from proebezeit.models.sim import BoardConfig, RunMetrics
from proebezeit.models.worker_input import RuleSet, WorkerInputV1
from proebezeit.sim.engine import run_board

DEFAULT_BASE_SEED = 20261111
Progress = Callable[[str, int, int], None]  # arm_id, runs_done, runs_total


@dataclass(frozen=True)
class ExperimentResult:
    experiment_id: str
    base_seed: int
    runs_per_arm: int
    arms: tuple[Arm, ...]
    results: tuple[ArmResult, ...]
    bottleneck: str | None


def run_arm(config: BoardConfig, seeds: Sequence[int]) -> list[RunMetrics]:
    return [run_board(config, seed=s).metrics for s in seeds]


def run_rotation(
    experiment_id: str,
    board: BoardConfig,
    worker: WorkerInputV1,
    rule_set: RuleSet,
    runs_per_arm: int,
    base_seed: int = DEFAULT_BASE_SEED,
    csv_stream: IO[str] | None = None,
    progress: Progress | None = None,
    processes: int = 1,
    n_boot: int = 2000,
) -> ExperimentResult:
    if runs_per_arm < 1:
        raise ValueError("runs_per_arm must be >= 1")
    arms = rotation_arms(board, worker, rule_set)
    seeds = [base_seed + i for i in range(runs_per_arm)]
    sink = CsvSink(csv_stream, board.stage_ids()) if csv_stream is not None else None

    runs: dict[str, list[RunMetrics]] = {}
    if processes > 1:
        with ProcessPoolExecutor(max_workers=processes) as pool:
            futures = [pool.submit(run_arm, a.config, seeds) for a in arms]
            for a, f in zip(arms, futures, strict=True):
                runs[a.arm_id] = f.result()
    for a in arms:
        if a.arm_id not in runs:
            out: list[RunMetrics] = []
            for i, s in enumerate(seeds):
                out.append(run_board(a.config, seed=s).metrics)
                if progress is not None and (i + 1) % 100 == 0:
                    progress(a.arm_id, i + 1, runs_per_arm)
            runs[a.arm_id] = out
        if sink is not None:
            for i, m in enumerate(runs[a.arm_id]):
                sink.write(experiment_id, a.arm_id, i, m)
        if progress is not None:
            progress(a.arm_id, runs_per_arm, runs_per_arm)

    results: list[ArmResult] = []
    for a in arms:
        base_id = next(
            b.arm_id for b in arms if b.stage_id == BASELINE and b.swarming == a.swarming
        )
        results.append(compare(a.arm_id, runs[base_id], runs[a.arm_id], n_boot=n_boot))
    base_noswarm = next(b for b in arms if b.stage_id == BASELINE and not b.swarming)
    return ExperimentResult(
        experiment_id, base_seed, runs_per_arm, tuple(arms), tuple(results),
        bottleneck(runs[base_noswarm.arm_id]),
    )  # fmt: skip
