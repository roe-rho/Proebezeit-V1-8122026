"""WorkerInputV1 - the only object that crosses the privacy wall (docs/03 section 6).

It carries counts, ESCO URIs, months and integer factors. Never names, dates of birth, text from the
CV or anything else that identifies a person. Factors and HHI are scaled integers so the canonical
JSON used for hashing never contains floats.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RuleSet = Literal["off-v1", "mild-v1", "steep-v1"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class StageStatus(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    UNKNOWN = "UNKNOWN"
    INELIGIBLE = "INELIGIBLE"


class ItemMetrics(Strict):
    months: int = Field(ge=0)  # occupation: merged months; skill: weighted months
    recency_months: int | None = Field(default=None, ge=0)  # None = never used in a dated job
    evidence_level: int = Field(ge=0, le=3)
    corroboration_count: int = Field(ge=0)


class ProfileMatrix(Strict):
    occupations: dict[str, ItemMetrics] = Field(default_factory=dict)  # key = ESCO occupation URI
    skills: dict[str, ItemMetrics] = Field(default_factory=dict)  # key = ESCO skill URI
    variety_count: int = Field(ge=0)
    variety_hhi_ppm: int = Field(ge=0, le=1_000_000)  # HHI x 10^6
    unverified: tuple[str, ...] = ()  # labels only, never CV text


class StageFit(Strict):
    industry_id: str
    stage_id: str
    stage_months: int = Field(ge=0)
    status: StageStatus
    speed_factor_milli: int = Field(ge=500, le=2000)  # x1000, 850 = x0.85
    rule_set: RuleSet
    novice: bool


class SealInfo(Strict):
    cv_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_tag: str
    model_digest: str
    prompt_version: str
    ollama_options: dict[str, int | float | bool]
    embedding_model: str
    esco_version: Literal["1.2.1", "none"]  # "none": items are role categories (B24)
    taxonomy_db_sha256: str
    schema_version: Literal["WorkerInputV1"]
    reference_date: date
    confirmation_log_sha256: str


class WorkerInputV1(Strict):
    worker_id: str = Field(pattern=r"^wrk_[0-9a-f]{8}$")
    review_status: Literal["CONFIRMED_UNEDITED", "CONFIRMED_WITH_EDIT"]
    matrix: ProfileMatrix
    stage_fits: tuple[StageFit, ...]  # all stages of all industries, all 3 rule sets
    quality: Literal["scenario_default"] = "scenario_default"
    variability: Literal["scenario_default"] = "scenario_default"
    seal: SealInfo
    profile_sha256: str | None = None  # excluded from hash
    sealed_at: str | None = None  # excluded from hash
    audit_ref: str | None = None  # excluded from hash

    def fit(self, industry_id: str, stage_id: str, rule_set: RuleSet) -> StageFit:
        for f in self.stage_fits:
            if (f.industry_id, f.stage_id, f.rule_set) == (industry_id, stage_id, rule_set):
                return f
        raise KeyError(f"no stage fit for {industry_id}/{stage_id}/{rule_set}")
