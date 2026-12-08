"""Demo profiles for tests and the board lab. They are not CVs: no seal of a real upload exists.

``demo_worker`` builds a ``WorkerInputV1`` straight from stage months, with a placeholder seal whose
hashes are all zeros so it can never be mistaken for a sealed CV profile.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from proebezeit.data.stage_fit import all_stage_fits
from proebezeit.models.worker_input import ProfileMatrix, SealInfo, WorkerInputV1

ZERO_SHA = "0" * 64


def demo_worker(stage_months: Mapping[str, int], worker_id: str = "wrk_00000000") -> WorkerInputV1:
    return WorkerInputV1(
        worker_id=worker_id,
        review_status="CONFIRMED_UNEDITED",
        matrix=ProfileMatrix(variety_count=0, variety_hhi_ppm=0),
        stage_fits=all_stage_fits(stage_months),
        seal=SealInfo(
            cv_sha256=ZERO_SHA,
            model_tag="demo",
            model_digest="demo",
            prompt_version="demo",
            ollama_options={},
            embedding_model="demo",
            esco_version="1.2.1",
            taxonomy_db_sha256=ZERO_SHA,
            schema_version="WorkerInputV1",
            reference_date=date(2026, 12, 1),
            confirmation_log_sha256=ZERO_SHA,
        ),
    )
