"""Pull-based Kanban engine on SimPy (docs/02 TRD, DECISION_LOG C11/C12/D12/D13).

Rules implemented:
- Backlog -> 1..6 stages -> Done. A card moves only when the next column has a free WIP slot;
  moves are resolved downstream first (pull).
- Handoff freeze: a finished card that cannot move keeps its WIP slot AND its worker.
- Rework: the stage ``rework_from`` may send a card back to ``rework_to`` (max ``rework_max``
  returns). A stage with its own ``rework_p`` (board lab editor) sends work back to the stage
  directly before it with that chance, using the same draws. A return goes back at once, even if that exceeds the upstream WIP limit (G15); the
  upstream column then pulls nothing new until it is back under its limit.
- External blocking: at the start of an attempt the card may be blocked for a pre-drawn time; it keeps
  its slot and releases the worker unless ``block_holds_worker``.
- Swarming (optional): an idle CV worker with no work at home may start a queued card at a downstream
  stage listed in ``swarm_to``. Never mid-task, never while holding a card. Synthetic workers never swarm.
- Outcomes: drained / deadlocked (no future event, not drained) / capped_horizon / capped_events.
- Idle-reason codes per worker: busy, swarming, held, wip_capped, starved, no_work_left, over the
  window [0, makespan]. S_up = starved / staffed time.
- D_CFD = area between the arrival curve (backlog included) and the Done curve.

All randomness comes from ``Draws`` (CRN) indexed [card, stage, attempt].
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, cast

import numpy as np
import simpy

from proebezeit.models.sim import BoardConfig, Outcome, RunMetrics, WorkerSpec
from proebezeit.sim.crn import Draws

INF = math.inf
WORKER_STATES = ("busy", "swarming", "held", "wip_capped", "starved", "no_work_left")
STAGE_STATES = ("queue", "active", "freeze", "blocked")


class CardState(StrEnum):
    BACKLOG = "backlog"
    QUEUED = "queued"
    ACTIVE = "active"
    DONE_WAIT = "done_wait"  # finished at this stage, waiting for a slot (freeze)
    BLOCKED = "blocked"
    DONE = "done"


@dataclass
class Card:
    idx: int
    size: str
    arrival: float = 0.0
    loc: int = -1  # -1 backlog, 0..n-1 stage, n done
    state: CardState = CardState.BACKLOG
    worker: int | None = None
    attempts: list[int] = field(default_factory=list)
    block_cleared: bool = False
    next_loc: int | None = None
    rework: bool = False  # current queue position is a rework return
    returning: bool = False  # waiting to move back (rework) -> priority
    entered: float | None = None
    done_t: float | None = None
    active_h: float = 0.0
    wait_since: float = 0.0
    queued_since: float = 0.0
    service_start: float = 0.0
    max_loc: int = -1
    touched_cv: bool = False  # a CV worker has worked on this card (plum pin on the board)


@dataclass
class Worker:
    idx: int
    spec: WorkerSpec
    home: int
    swarm_to: tuple[int, ...]
    card: int | None = None
    at: int | None = None
    last: tuple[float, str, int, int] | None = None  # (t, action, card idx, stage idx)
    times: dict[str, float] = field(default_factory=lambda: dict.fromkeys(WORKER_STATES, 0.0))


@dataclass
class RunResult:
    metrics: RunMetrics
    frames: list[dict[str, Any]]
    used_draws: dict[tuple[int, int, int], float]
    worker_times: dict[str, dict[str, float]]
    cards: list[dict[str, Any]] = field(default_factory=list)  # per-card record after the run


class Engine:
    def __init__(self, config: BoardConfig, seed: int, record: bool = False) -> None:
        self.cfg = config
        self.seed = seed
        self.record = record
        self.n = len(config.stages)
        self.ids = config.stage_ids()
        self.wip = [s.wip_limit for s in config.stages]
        sc = config.scenario
        self.scale = list(sc.stage_scale) if sc.stage_scale else [1.0] * self.n
        # per stage: chance and target of a rework return
        self.rework_p = [0.0] * self.n
        self.rework_to: list[int | None] = [None] * self.n
        if sc.rework_from in self.ids and sc.rework_to in self.ids:
            i = self.ids.index(sc.rework_from)
            self.rework_p[i] = sc.rework_p
            self.rework_to[i] = self.ids.index(sc.rework_to)
        for i, st in enumerate(config.stages):
            if st.rework_p is not None and i > 0:
                self.rework_p[i] = st.rework_p
                self.rework_to[i] = i - 1
        attempts = sc.rework_max + 1
        self.draws = Draws.make(seed, config.cards, self.n, attempts)
        sizes = list(sc.size_mix)
        cum = np.cumsum([sc.size_mix[s] for s in sizes])
        self.cards: list[Card] = []
        for k in range(config.cards):
            pick = int(np.searchsorted(cum, self.draws.size_u[k], side="right"))
            size = sizes[min(pick, len(sizes) - 1)]
            self.cards.append(Card(idx=k, size=size, attempts=[0] * self.n))
        self.workers = [
            Worker(
                idx=i,
                spec=w,
                home=self.ids.index(w.home),
                swarm_to=tuple(sorted(self.ids.index(s) for s in w.swarm_to)),
            )
            for i, w in enumerate(config.seats())
        ]
        self.stage_cards: list[list[int]] = [[] for _ in range(self.n)]
        self.backlog: deque[int] = deque()
        self.env = simpy.Environment()
        self.t = 0.0
        self.arrived = 0
        self.done = 0
        self.pending_arrivals = 0
        self.rework_count = 0
        self.events = 0
        # accumulators over [0, t]
        self.wip_area = 0.0
        self.dcfd_area = 0.0
        self.freeze_area = 0.0
        self.block_area = 0.0
        self.stage_busy = [0.0] * self.n
        # card-hours per stage and card state (heatmap): queue, active, freeze, blocked
        self.stage_state = [dict.fromkeys(STAGE_STATES, 0.0) for _ in range(self.n)]
        self.frames: list[dict[str, Any]] = []
        self.used: dict[tuple[int, int, int], float] = {}

    # ------------------------------------------------------------------ helpers
    def _schedule(self, delay: float, value: tuple[str, int]) -> None:
        ev = self.env.timeout(delay, value=value)
        ev.callbacks.append(self._on_event)

    def _base_time(self, c: Card, i: int, att: int) -> float:
        sc = self.cfg.scenario
        base = sc.size_hours[c.size] * self.scale[i]  # type: ignore[index]
        a = min(att, self.draws.attempts - 1)
        if sc.service_dist == "deterministic":
            x = base
        elif sc.service_dist == "lognormal":
            x = base * math.exp(sc.sigma * float(self.draws.normal[c.idx, i, a]))
        else:
            x = base * float(self.draws.expo[c.idx, i, a])
        self.used[(c.idx, i, a)] = x
        return x

    def _in_stages(self) -> int:
        return sum(len(s) for s in self.stage_cards)

    def _classify(self, w: Worker) -> str:
        if w.card is not None:
            c = self.cards[w.card]
            if c.state == CardState.ACTIVE:
                return "busy" if w.at == w.home else "swarming"
            return "held"
        i = w.home
        if len(self.stage_cards[i]) >= self.wip[i]:
            return "wip_capped"
        if i == 0 and self.backlog and self._conwip_full():
            return "wip_capped"
        upstream = bool(self.backlog) or self.pending_arrivals > 0
        upstream = upstream or any(self.stage_cards[k] for k in range(i))
        return "starved" if upstream else "no_work_left"

    def _conwip_full(self) -> bool:
        lim = self.cfg.conwip_limit
        return lim is not None and self._in_stages() >= lim

    # ------------------------------------------------------------------ time
    def _advance(self, t: float) -> None:
        dt = t - self.t
        if dt > 0:
            self.wip_area += self._in_stages() * dt
            self.dcfd_area += (self.arrived - self.done) * dt
            for i, cards in enumerate(self.stage_cards):
                acc = self.stage_state[i]
                for k in cards:
                    st = self.cards[k].state
                    if st == CardState.DONE_WAIT:
                        self.freeze_area += dt
                        acc["freeze"] += dt
                    elif st == CardState.BLOCKED:
                        self.block_area += dt
                        acc["blocked"] += dt
                    elif st == CardState.ACTIVE:
                        acc["active"] += dt
                    else:
                        acc["queue"] += dt
            for w in self.workers:
                state = self._classify(w)
                w.times[state] += dt
                if state in ("busy", "swarming") and w.at is not None:
                    self.stage_busy[w.at] += dt
        self.t = t

    # ------------------------------------------------------------------ events
    def _on_event(self, ev: simpy.events.Event) -> None:
        kind, k = cast(tuple[str, int], ev.value)
        c = self.cards[k]
        if kind == "arrive":
            self.arrived += 1
            self.pending_arrivals -= 1
            c.arrival = self.env.now
            self.backlog.append(k)
            if k + 1 < len(self.cards):
                rate = self.cfg.arrival_rate or 1.0
                self._schedule(float(self.draws.arrival_e[k + 1]) / rate, ("arrive", k + 1))
        elif kind == "done":
            i = c.loc
            c.active_h += self.env.now - c.service_start
            att = c.attempts[i] - 1
            sc = self.cfg.scenario
            a = min(att, self.draws.attempts - 1)
            to = self.rework_to[i]
            if (
                to is not None
                and att < sc.rework_max
                and float(self.draws.rework_u[k, i, a]) < self.rework_p[i]
            ):
                c.next_loc = to
                c.returning = True
                self.rework_count += 1
            else:
                c.next_loc = i + 1
                c.returning = False
            c.state = CardState.DONE_WAIT
            c.wait_since = self.env.now
            if c.worker is not None:
                self.workers[c.worker].last = (self.env.now, "finished", k, i)
        elif kind == "unblock":
            if c.worker is not None:  # block held the worker: start service directly
                self._start_service(c, self.workers[c.worker], c.loc)
            else:
                c.state = CardState.QUEUED
                c.queued_since = self.env.now

    # ------------------------------------------------------------------ actions
    def _move(self, c: Card, j: int) -> None:
        self.stage_cards[c.loc].remove(c.idx)
        if c.worker is not None:
            w = self.workers[c.worker]
            w.last = (self.env.now, "returned" if j < c.loc else "handed_off", c.idx, j)
            w.card = None
            w.at = None
            c.worker = None
        back = j < c.loc
        if j == self.n:
            c.loc = j
            c.state = CardState.DONE
            c.done_t = self.env.now
            self.done += 1
        else:
            self._enter(c, j, rework=back)

    def _enter(self, c: Card, j: int, rework: bool = False) -> None:
        c.loc = j
        c.state = CardState.QUEUED
        c.block_cleared = False
        c.rework = rework
        c.returning = False
        c.queued_since = self.env.now
        c.max_loc = max(c.max_loc, j)
        self.stage_cards[j].append(c.idx)

    def _start(self, c: Card, w: Worker, i: int) -> bool:
        """Start an attempt; returns True if the worker is now occupied."""
        sc = self.cfg.scenario
        att = c.attempts[i]
        a = min(att, self.draws.attempts - 1)
        if (
            not c.block_cleared
            and sc.block_p > 0
            and float(self.draws.block_u[c.idx, i, a]) < sc.block_p
        ):
            c.block_cleared = True
            c.state = CardState.BLOCKED
            self._schedule(
                sc.block_mean_h * float(self.draws.block_e[c.idx, i, a]), ("unblock", c.idx)
            )
            if self.cfg.block_holds_worker:
                c.worker = w.idx
                w.card = c.idx
                w.at = i
                w.last = (self.env.now, "blocked", c.idx, i)
                return True
            return False
        self._start_service(c, w, i)
        return True

    def _start_service(self, c: Card, w: Worker, i: int) -> None:
        att = c.attempts[i]
        c.attempts[i] += 1
        dur = self._base_time(c, i, att) * w.spec.factor(self.ids[i])
        c.state = CardState.ACTIVE
        c.worker = w.idx
        c.service_start = self.env.now
        c.touched_cv = c.touched_cv or w.spec.is_cv
        w.card = c.idx
        w.at = i
        w.last = (self.env.now, "started" if i == w.home else "swarmed", c.idx, i)
        self._schedule(dur, ("done", c.idx))

    def _queued(self, i: int) -> list[Card]:
        qs = [self.cards[k] for k in self.stage_cards[i] if self.cards[k].state == CardState.QUEUED]
        qs.sort(key=lambda c: (not c.rework, c.queued_since, c.idx))
        return qs

    def _dispatch(self) -> None:
        changed = True
        while changed:
            changed = False
            # 1. handoffs, downstream first; rework returns have priority for a slot
            waiting = [
                self.cards[k]
                for cards in self.stage_cards
                for k in cards
                if self.cards[k].state == CardState.DONE_WAIT
            ]
            for j in range(self.n, -1, -1):
                cands = [c for c in waiting if c.next_loc == j]
                if not cands:
                    continue
                cands.sort(key=lambda c: (not c.returning, c.wait_since, c.idx))
                free = len(cands) if j == self.n else self.wip[j] - len(self.stage_cards[j])
                for c in cands:
                    # Rework returns are sent back, not pulled: they may exceed the upstream WIP
                    # limit (DECISION_LOG G15) - otherwise QA and Development wait on each other.
                    if c.returning or free > 0:
                        self._move(c, j)
                        free -= 1
                        changed = True
            # 2. pull from backlog
            while (
                self.backlog and len(self.stage_cards[0]) < self.wip[0] and not self._conwip_full()
            ):
                c = self.cards[self.backlog.popleft()]
                c.entered = self.env.now
                self._enter(c, 0)
                changed = True
            # 3. home workers take queued cards
            for i in range(self.n - 1, -1, -1):
                for w in self.workers:
                    if w.home != i or w.card is not None:
                        continue
                    for c in self._queued(i):
                        if self._start(c, w, i):
                            changed = True
                            break
                        changed = True
            # 4. swarming: idle CV workers with nothing at home help downstream
            if self.cfg.swarming:
                for w in self.workers:
                    if w.card is not None or not w.spec.is_cv or self._queued(w.home):
                        continue
                    for j in w.swarm_to:
                        q = self._queued(j)
                        if q and self._start(q[0], w, j):
                            changed = True
                            break

    # ------------------------------------------------------------------ frames
    def _frame(self) -> None:
        t = self.t
        cols = ["backlog", *self.ids, "done"]
        cards = []
        for c in self.cards:
            if c.loc == -1 and c.state != CardState.BACKLOG:
                continue
            cards.append(
                {
                    "id": c.idx + 1,
                    "col": cols[c.loc + 1],
                    "state": c.state.value,
                    "size": c.size,
                    "worker": self.workers[c.worker].spec.worker_id
                    if c.worker is not None
                    else None,
                    "attempt": c.attempts[c.loc] if 0 <= c.loc < self.n else 0,
                    "rework": c.rework or c.returning,
                    "cv": c.touched_cv,
                    "stage_idx": c.loc if 0 <= c.loc < self.n else None,
                    "done_t": c.done_t,
                    "age": round(t - c.entered, 3)
                    if c.entered is not None and c.done_t is None
                    else None,
                    "lead": None if c.done_t is None else round(c.done_t - c.arrival, 2),
                    "wait": round(t - c.wait_since, 2) if c.state == CardState.DONE_WAIT else None,
                }
            )
        workers = []
        for w in self.workers:
            state = self._classify(w)
            at = w.at if w.at is not None else w.home
            workers.append(
                {
                    "id": w.spec.worker_id,
                    "col": self.ids[at],
                    "home": self.ids[w.home],
                    "cv": w.spec.is_cv,
                    "state": state,
                    "card": None if w.card is None else w.card + 1,
                    # duration factor x1000 at the stage it is in (1000 = base speed)
                    "factor_milli": w.spec.factors_milli.get(self.ids[at], 1000),
                    "last": None
                    if w.last is None
                    else {
                        "t": round(w.last[0], 3),
                        "act": w.last[1],
                        "card": w.last[2] + 1,
                        "col": "done" if w.last[3] >= self.n else self.ids[w.last[3]],
                    },
                }
            )
        staffed = len(self.workers) * t
        starved = sum(w.times["starved"] for w in self.workers)
        leads = [c.done_t - c.arrival for c in self.cards if c.done_t is not None]
        cycles = [
            c.done_t - c.entered
            for c in self.cards
            if c.done_t is not None and c.entered is not None
        ]
        active_done = sum(c.active_h for c in self.cards if c.done_t is not None)

        def q(vals: list[float], p: float) -> float | None:
            return float(np.percentile(vals, p)) if vals else None

        def mean(vals: list[float]) -> float | None:
            return float(np.mean(vals)) if vals else None

        ages = [t - c.entered for c in self.cards if c.entered is not None and c.done_t is None]
        reached = [sum(1 for c in self.cards if c.max_loc >= i) for i in range(self.n)]

        self.frames.append(
            {
                "t": round(t, 4),
                "cards": cards,
                "workers": workers,
                "wip": {
                    sid: [len(self.stage_cards[i]), self.wip[i]] for i, sid in enumerate(self.ids)
                },
                "cfd": {
                    "arrived": self.arrived,
                    "reached": reached,
                    "done": self.done,
                },
                "metrics": {
                    "done": self.done,
                    "throughput_per_h": self.done / t if t > 0 else 0.0,
                    "avg_wip": self.wip_area / t if t > 0 else 0.0,
                    "flow_eff": active_done / sum(leads) if leads else 0.0,
                    "freeze_h": self.freeze_area,
                    "s_up": starved / staffed if staffed > 0 else 0.0,
                    "d_cfd": self.dcfd_area,
                    "rework": self.rework_count,
                    "block_h": self.block_area,
                    "wip": self._in_stages(),
                    "lead_p50": q(leads, 50),
                    "lead_p70": q(leads, 70),
                    "lead_p85": q(leads, 85),
                    "lead_p95": q(leads, 95),
                    "cycle_p50": q(cycles, 50),
                    "cycle_p70": q(cycles, 70),
                    "cycle_p85": q(cycles, 85),
                    "cycle_p95": q(cycles, 95),
                    # classic Kanban metrics (means, WIP age, time in column)
                    "lead_mean": mean(leads),
                    "cycle_mean": mean(cycles),
                    "age_avg": mean(ages),
                    "age_max": max(ages) if ages else None,
                    "stage_avg_h": {
                        sid: round(sum(self.stage_state[i].values()) / reached[i], 3)
                        if reached[i]
                        else None
                        for i, sid in enumerate(self.ids)
                    },
                    "stage_state_h": {
                        sid: {k: round(v, 3) for k, v in self.stage_state[i].items()}
                        for i, sid in enumerate(self.ids)
                    },
                    "worker_state_h": {
                        w.spec.worker_id: {k: round(v, 3) for k, v in w.times.items()}
                        for w in self.workers
                    },
                },
            }
        )

    # ------------------------------------------------------------------ run
    def run(self) -> RunResult:
        cfg = self.cfg
        if cfg.arrival_rate is None:
            for c in self.cards:
                c.arrival = 0.0
                self.backlog.append(c.idx)
            self.arrived = len(self.cards)
        else:
            self.pending_arrivals = len(self.cards)
            self._schedule(float(self.draws.arrival_e[0]) / cfg.arrival_rate, ("arrive", 0))
        if self.record:
            self._frame()  # start state: every card still in the Backlog, nothing pulled yet
        self._dispatch()
        if self.record:
            self._frame()
        outcome: Outcome | None = None
        while self.done < len(self.cards):
            t = self.env.peek()
            if t == INF:
                outcome = Outcome.DEADLOCKED
                break
            if t > cfg.horizon_h:
                self._advance(cfg.horizon_h)
                outcome = Outcome.CAPPED_HORIZON
                break
            if self.events >= cfg.event_guard:
                outcome = Outcome.CAPPED_EVENTS
                break
            self._advance(t)
            while self.env.peek() == t:
                self.env.step()
                self.events += 1
            self._dispatch()
            if self.record:
                self._frame()
        if outcome is None:
            outcome = Outcome.DRAINED
        return RunResult(
            metrics=self._metrics(outcome),
            frames=self.frames,
            used_draws=self.used,
            worker_times={w.spec.worker_id: dict(w.times) for w in self.workers},
            cards=[
                {
                    "id": c.idx + 1,
                    "size": c.size,
                    "entered": c.entered,
                    "done_t": c.done_t,
                    "lead": None if c.done_t is None else c.done_t - c.arrival,
                    "cycle": None
                    if c.done_t is None or c.entered is None
                    else c.done_t - c.entered,
                    "active_h": c.active_h,
                    "cv": c.touched_cv,
                }
                for c in self.cards
            ],
        )

    def _metrics(self, outcome: Outcome) -> RunMetrics:
        T = self.t
        done = [c for c in self.cards if c.done_t is not None]
        leads = np.array([c.done_t - c.arrival for c in done]) if done else np.zeros(0)  # type: ignore[operator]
        cycles = np.array([c.done_t - c.entered for c in done]) if done else np.zeros(0)  # type: ignore[operator]

        def pct(a: np.ndarray, q: float) -> float:
            return float(np.percentile(a, q)) if a.size else math.nan

        drained = outcome == Outcome.DRAINED
        sum_cycle = float(cycles.sum())
        sum_lead = float(leads.sum())
        ll_err = (
            abs(self.wip_area - sum_cycle) / sum_cycle if drained and sum_cycle > 0 else math.nan
        )
        dcfd_err = (
            abs(self.dcfd_area - sum_lead) / sum_lead if drained and sum_lead > 0 else math.nan
        )
        staffed = len(self.workers) * T
        starved = sum(w.times["starved"] for w in self.workers)
        util: dict[str, float] = {}
        s_up_stage: dict[str, float] = {}
        for i, sid in enumerate(self.ids):
            home = [w for w in self.workers if w.home == i]
            denom = len(home) * T
            util[sid] = self.stage_busy[i] / denom if denom > 0 else math.nan
            s_up_stage[sid] = (
                sum(w.times["starved"] for w in home) / denom if denom > 0 else math.nan
            )
        return RunMetrics(
            seed=self.seed,
            outcome=outcome,
            makespan_h=T,
            cards_done=len(done),
            throughput_per_h=len(done) / T if T > 0 else 0.0,
            lead_p50=pct(leads, 50),
            lead_p85=pct(leads, 85),
            lead_p95=pct(leads, 95),
            cycle_p50=pct(cycles, 50),
            cycle_p85=pct(cycles, 85),
            cycle_p95=pct(cycles, 95),
            avg_wip=self.wip_area / T if T > 0 else 0.0,
            flow_eff=sum(c.active_h for c in done) / sum_lead if sum_lead > 0 else 0.0,
            s_up=starved / staffed if staffed > 0 else 0.0,
            freeze_h=self.freeze_area,
            d_cfd=self.dcfd_area,
            rework_count=self.rework_count,
            block_h=self.block_area,
            littles_law_err=ll_err,
            dcfd_check_err=dcfd_err,
            events=self.events,
            stage_util=util,
            stage_s_up=s_up_stage,
        )


def run_board(config: BoardConfig, seed: int, record: bool = False) -> RunResult:
    return Engine(config, seed, record).run()
