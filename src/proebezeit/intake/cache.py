"""Proposal cache (docs/03 section 5). Stores what the extractor proposed for a CV (line ranges, enums,
ids), never CV text, under ``cache/<cache_key>.json``. A hit skips the model; the reviewer still has
to decide on every entry.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from pydantic import TypeAdapter

from proebezeit.data.hashing import sha256_bytes
from proebezeit.models.intake import ProposedEntry

SCHEMA_VERSION = "ProposedEntryV1"
_KEY = re.compile(r"^[0-9a-f]{64}$")
_ENTRIES = TypeAdapter(tuple[ProposedEntry, ...])


def cache_key(
    cv_sha256: str, tables_sha256: str, model_digest: str, prompt_version: str, reference: date
) -> str:
    parts = (cv_sha256, SCHEMA_VERSION, tables_sha256, model_digest, prompt_version,
             reference.isoformat())  # fmt: skip
    return sha256_bytes("|".join(parts).encode("utf-8"))


class ProposalCache:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        if not _KEY.match(key):
            raise ValueError("bad cache key")
        return self.root / f"{key}.json"

    def get(self, key: str) -> tuple[ProposedEntry, ...] | None:
        p = self._path(key)
        if not p.is_file():
            return None
        try:
            return _ENTRIES.validate_json(p.read_bytes())
        except ValueError:
            return None  # a damaged cache file is ignored, never trusted

    def put(self, key: str, entries: tuple[ProposedEntry, ...]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        data = [e.model_dump(mode="json") for e in entries]
        self._path(key).write_text(json.dumps(data, sort_keys=True), "utf-8")
