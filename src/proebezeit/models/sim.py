"""Pydantic models for board configuration and run results (docs/03 section 6)."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ServiceDist = Literal["deterministic", "lognormal", "exponential"]
Size = Literal["S", "M", "L"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ScenarioConfig(Strict):
    """Randomness and special behaviour of one industry (DECISION_LOG D13)."""

    service_dist: ServiceDist
    size_hours: dict[Size, float]  # deterministic value / lognormal median / exponential mean
    size_mix: dict[Size, float]  # probabilities, must sum to 1
    sigma: float = Field(default=0.6, ge=0, le=3)
    stage_scale: tuple[float, ...] | None = None  # per-stage multiplier on size_hours
    rework_from: str | None = None  # stage_id that may send work back
    rework_to: str | None = None  # stage_id that receives the rework
    rework_p: float = Field(default=0.0, ge=0, le=1)
    rework_max: int = Field(default=3, ge=0, le=10)
    block_p: float = Field(default=0.0, ge=0, le=1)
    block_mean_h: float = Field(default=0.0, ge=0)

    @model_validator(mode="after")
    def _check(self) -> ScenarioConfig:
        if abs(sum(self.size_mix.values()) - 1.0) > 1e-9:
            raise ValueError("size_mix must sum to 1")
        if set(self.size_mix) - set(self.size_hours):
            raise ValueError("every size in size_mix needs size_hours")
        if any(v <= 0 for v in self.size_hours.values()):
            raise ValueError("size_hours must be positive")
        if (self.rework_from is None) != (self.rework_to is None):
            raise ValueError("rework_from and rework_to go together")
        return self


class StageConfig(Strict):
    stage_id: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    label: str = Field(min_length=1, max_length=40)
    wip_limit: int = Field(ge=1, le=10_000)  # UI limits 1-20; validation runs use larger
    workers: int = Field(ge=0, le=12)
    pen: str = "ink"
    # Board lab stage editor: chance that a card finished here goes back to the stage directly
    # before (None = only the scenario's rework_from/rework_to applies). DECISION_LOG B16.
    rework_p: float | None = Field(default=None, ge=0, le=1)


class WorkerSpec(Strict):
    """One worker seat. Synthetic workers are I-shaped: home stage only, factor 1000."""

    worker_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,16}$")
    home: str  # stage_id
    is_cv: bool = False
    factors_milli: dict[str, int] = Field(default_factory=dict)  # stage_id -> factor x1000
    swarm_to: tuple[str, ...] = ()  # downstream stage_ids where this worker is eligible

    def factor(self, stage_id: str) -> float:
        return self.factors_milli.get(stage_id, 1000) / 1000


class BoardConfig(Strict):
    industry_id: str = "custom"
    stages: tuple[StageConfig, ...] = Field(min_length=1, max_length=6)
    scenario: ScenarioConfig
    cards: int = Field(default=30, ge=1, le=100_000)
    horizon_h: float = Field(default=240.0, gt=0)
    event_guard: int = Field(default=250_000, gt=0)
    swarming: bool = False
    block_holds_worker: bool = False  # DECISION_LOG D12
    workers: tuple[WorkerSpec, ...] | None = None  # None = synthetic seats from stage.workers
    arrival_rate: float | None = Field(default=None, gt=0)  # open Poisson arrivals (validation)
    conwip_limit: int | None = Field(default=None, ge=1)  # total cards inside stages

    @model_validator(mode="after")
    def _check(self) -> BoardConfig:
        ids = [s.stage_id for s in self.stages]
        if len(set(ids)) != len(ids):
            raise ValueError("stage ids must be unique")
        if self.stages[0].rework_p:
            raise ValueError("the first stage has no stage before it to send rework to")
        sc = self.scenario
        if sc.stage_scale is not None and len(sc.stage_scale) != len(self.stages):
            raise ValueError("stage_scale needs one value per stage")
        if self.workers is not None:
            for w in self.workers:
                if w.home not in ids or any(s not in ids for s in w.swarm_to):
                    raise ValueError(f"worker {w.worker_id} references an unknown stage")
                home_i = ids.index(w.home)
                if any(ids.index(s) <= home_i for s in w.swarm_to):
                    raise ValueError("swarming is downstream only")
            if len({w.worker_id for w in self.workers}) != len(self.workers):
                raise ValueError("worker ids must be unique")
        return self

    def stage_ids(self) -> list[str]:
        return [s.stage_id for s in self.stages]

    def seats(self) -> tuple[WorkerSpec, ...]:
        if self.workers is not None:
            return self.workers
        out: list[WorkerSpec] = []
        n = 0
        for s in self.stages:
            for _ in range(s.workers):
                n += 1
                out.append(WorkerSpec(worker_id=f"S{n}", home=s.stage_id))
        return tuple(out)


class Outcome(StrEnum):
    DRAINED = "drained"
    DEADLOCKED = "deadlocked"
    CAPPED_HORIZON = "capped_horizon"
    CAPPED_EVENTS = "capped_events"


class RunMetrics(Strict):
    """One CSV row per run (docs/03 RunRow, simulation part)."""

    seed: int
    outcome: Outcome
    makespan_h: float
    cards_done: int
    throughput_per_h: float
    lead_p50: float
    lead_p85: float
    lead_p95: float
    cycle_p50: float
    cycle_p85: float
    cycle_p95: float
    avg_wip: float
    flow_eff: float
    s_up: float
    freeze_h: float
    d_cfd: float
    rework_count: int
    block_h: float
    littles_law_err: float
    dcfd_check_err: float
    events: int
    stage_util: dict[str, float]
    stage_s_up: dict[str, float]
