"""Append-only, hash-chained audit log (docs/03 section 9, DECISION_LOG S5).

``hash = sha256(prev_hash + canonical_json(record without hash))``. Records hold ids, line numbers,
enums and error codes only: a check refuses any string value longer than ``MAX_STR`` so a CV line
cannot slip in by accident.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from proebezeit.data.hashing import canonical_json, sha256_bytes

GENESIS = "0" * 64
MAX_STR = 80
Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


def _no_text(value: Any, path: str = "") -> None:
    if isinstance(value, str) and len(value) > MAX_STR:
        raise ValueError(f"audit value too long at {path or 'root'}: audit holds codes, not text")
    if isinstance(value, dict):
        for k, v in value.items():
            _no_text(v, f"{path}.{k}")
    elif isinstance(value, list | tuple):
        for i, v in enumerate(value):
            _no_text(v, f"{path}[{i}]")


class AuditLog:
    def __init__(self, path: Path, clock: Clock = utc_now) -> None:
        self.path = path
        self.clock = clock
        self.records: list[dict[str, Any]] = []
        if path.is_file():
            for raw in path.read_text("utf-8").splitlines():
                if raw.strip():
                    self.records.append(json.loads(raw))

    @property
    def head(self) -> str:
        return str(self.records[-1]["hash"]) if self.records else GENESIS

    def append(self, event: str, actor: str = "system", **detail: Any) -> dict[str, Any]:
        _no_text(detail)
        rec: dict[str, Any] = {
            "seq": len(self.records) + 1,
            "ts": self.clock().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "actor": actor,
            "event": event,
            "detail": detail,
            "prev_hash": self.head,
        }
        rec["hash"] = sha256_bytes(self.head.encode() + canonical_json(rec))
        self.records.append(rec)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
        return rec


def verify_chain(records: list[dict[str, Any]]) -> bool:
    prev = GENESIS
    for i, rec in enumerate(records, start=1):
        body = {k: v for k, v in rec.items() if k != "hash"}
        if rec.get("seq") != i or rec.get("prev_hash") != prev:
            return False
        if sha256_bytes(prev.encode() + canonical_json(body)) != rec.get("hash"):
            return False
        prev = str(rec["hash"])
    return True
