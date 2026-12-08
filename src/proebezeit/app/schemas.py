"""Request/response payloads of the board lab API (Pydantic, extra=forbid)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class StageRequest(Strict):
    stage_id: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    wip_limit: int = Field(ge=1, le=20)
    workers: int = Field(ge=1, le=12)
    demo_months: int = Field(default=0, ge=0, le=600)


class BoardRunRequest(Strict):
    industry_id: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    stages: tuple[StageRequest, ...] = Field(min_length=1, max_length=6)
    cards: int = Field(default=30, ge=1, le=200)
    seed: int = Field(default=20261111, ge=0, le=2**32 - 1)
    cv_stage: str | None = None  # stage where the demo CV worker replaces one synthetic seat
    rule_set: Literal["off-v1", "mild-v1", "steep-v1"] = "mild-v1"
    swarming: bool = False
    block_holds_worker: bool = False

    @model_validator(mode="after")
    def _check(self) -> BoardRunRequest:
        ids = [s.stage_id for s in self.stages]
        if len(set(ids)) != len(ids):
            raise ValueError("stages must be unique")
        if self.cv_stage is not None and self.cv_stage not in ids:
            raise ValueError("cv_stage must be one of the chosen stages")
        return self
