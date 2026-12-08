"""Per-CV workspaces: ``workspaces/<uuid4>/`` (git-ignored, deleted as a whole)."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path


def _check_id(ws_id: str) -> str:
    try:
        u = uuid.UUID(ws_id)
    except ValueError as e:
        raise ValueError("E_NOT_FOUND") from e
    if u.version != 4 or str(u) != ws_id:
        raise ValueError("E_NOT_FOUND")
    return ws_id


class Workspaces:
    def __init__(self, root: Path) -> None:
        self.root = root

    def create(self) -> str:
        ws_id = str(uuid.uuid4())
        (self.root / ws_id / "exports").mkdir(parents=True)
        return ws_id

    def path(self, ws_id: str) -> Path:
        p = self.root / _check_id(ws_id)
        if not p.is_dir():
            raise FileNotFoundError("E_NOT_FOUND")
        return p

    def delete(self, ws_id: str) -> None:
        shutil.rmtree(self.path(ws_id))

    def list(self) -> list[str]:
        if not self.root.is_dir():
            return []
        out = []
        for p in sorted(self.root.iterdir()):
            try:
                out.append(_check_id(p.name))
            except ValueError:
                continue
        return out
