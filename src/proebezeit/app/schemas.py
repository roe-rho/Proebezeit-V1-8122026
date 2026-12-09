"""Request/response payloads of the board lab API (Pydantic, extra=forbid)."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

STAGE_ID = r"^st_[1-9][0-9]?$"
CUSTOM_KIND = r"^custom_[1-9][0-9]?$"
Pen = Literal["dev", "qa", "ops", "design", "edu", "mfg"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _clean_name(v: str) -> str:
    v = " ".join(v.split())
    if not v or any(ord(ch) < 32 for ch in v):
        raise ValueError("stage names must be visible text")
    return v


class StageRequest(Strict):
    """One stage of the editor. ``stage_id`` is stable (st_1, st_2, ...) and keys every engine
    table; ``kind`` (an industry stage id) sets the pen and the CV stage fit; ``name`` is display
    only, so renaming never changes a seeded run (DECISION_LOG B16)."""

    stage_id: str = Field(pattern=STAGE_ID)
    kind: str = Field(pattern=r"^[a-z0-9_]{1,40}$")  # industry stage id, or custom_N
    name: str = Field(min_length=1, max_length=40)
    pen: Pen | None = None  # colour of a custom stage (industry stages bring their own)
    wip_limit: int = Field(ge=1, le=6)
    seats: int = Field(ge=1, le=4)
    rework_pct: int = Field(default=0, ge=0, le=50)
    demo_months: int = Field(default=0, ge=0, le=600)

    _name = field_validator("name")(_clean_name)

    @property
    def is_custom(self) -> bool:
        return re.match(CUSTOM_KIND, self.kind) is not None

    @model_validator(mode="after")
    def _custom(self) -> StageRequest:
        if self.is_custom and self.pen is None:
            raise ValueError("a custom stage needs a colour (pen)")
        if not self.is_custom and self.pen is not None:
            raise ValueError("only custom stages take a colour")
        return self


class BoardRunRequest(Strict):
    industry_id: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    stages: tuple[StageRequest, ...] = Field(min_length=2, max_length=6)
    cards: int = Field(default=30, ge=1, le=200)
    seed: int = Field(default=20261111, ge=0, le=2**32 - 1)
    cv_stage: str | None = None  # stage_id where the demo CV worker replaces one synthetic seat
    rule_set: Literal["off-v1", "mild-v1", "steep-v1"] = "mild-v1"
    swarming: bool = False
    block_holds_worker: bool = False

    @model_validator(mode="after")
    def _check(self) -> BoardRunRequest:
        ids = [s.stage_id for s in self.stages]
        if len(set(ids)) != len(ids):
            raise ValueError("stage ids must be unique")
        kinds = [s.kind for s in self.stages]
        if len(set(kinds)) != len(kinds):
            raise ValueError("each stage type can be on the board once")
        if self.stages[0].rework_pct:
            raise ValueError("the first stage has no stage before it to send rework to")
        if self.cv_stage is not None and self.cv_stage not in ids:
            raise ValueError("cv_stage must be one of the chosen stages")
        return self


class ForecastQuery(Strict):
    """Query of GET /board/runs/<id>/forecast (all values arrive as strings and are converted)."""

    frame: int = Field(ge=0)
    mode: Literal["when", "how_many"]
    items: int | None = Field(default=None, ge=1, le=200)  # When: cards still to finish
    blocks: int | None = Field(default=None, ge=1, le=60)  # How many: blocks of 8 h ahead

    @model_validator(mode="after")
    def _needs(self) -> ForecastQuery:
        if self.mode == "when" and self.items is None:
            raise ValueError("When needs items")
        if self.mode == "how_many" and self.blocks is None:
            raise ValueError("How many needs blocks")
        return self


class RenameRequest(Strict):
    names: dict[str, str] = Field(min_length=1, max_length=6)

    @field_validator("names")
    @classmethod
    def _names(cls, v: dict[str, str]) -> dict[str, str]:
        out = {}
        for k, name in v.items():
            if not re.match(STAGE_ID, k) or not 1 <= len(name) <= 40:
                raise ValueError("names need stage ids st_N and 1-40 characters")
            out[k] = _clean_name(name)
        return out
