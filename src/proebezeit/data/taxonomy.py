"""Read-only access to ``local_taxonomy.db`` (opened ``mode=ro&immutable=1``; never written)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from proebezeit.data.hashing import sha256_file


class Taxonomy:
    def __init__(self, path: Path) -> None:
        if not path.is_file():
            raise FileNotFoundError(
                f"taxonomy DB not found: {path} (run scripts/build_taxonomy.py)"
            )
        self.path = path
        self.sha256 = sha256_file(path)
        uri = f"{path.resolve().as_uri()}?mode=ro&immutable=1"
        self.con = sqlite3.connect(uri, uri=True, check_same_thread=False)

    def close(self) -> None:
        self.con.close()

    def meta(self) -> dict[str, str]:
        return dict(self.con.execute("SELECT key, value FROM meta ORDER BY key").fetchall())

    def stage_occupations(self, stage_id: str) -> list[str]:
        rows = self.con.execute(
            "SELECT occ_uri FROM stage_occupation WHERE stage_id = ? ORDER BY occ_uri", (stage_id,)
        )
        return [r[0] for r in rows]

    def stage_essential_skills(self, stage_id: str) -> list[str]:
        rows = self.con.execute(
            "SELECT skill_uri FROM stage_essential_skill WHERE stage_id = ? ORDER BY skill_uri",
            (stage_id,),
        )
        return [r[0] for r in rows]

    def occupation_label(self, uri: str, lang: str = "en") -> str | None:
        col = "label_de" if lang == "de" else "label_en"
        row = self.con.execute(
            f"SELECT {col} FROM esco_occupation WHERE uri = ?",  # noqa: S608 - col is fixed
            (uri,),
        ).fetchone()
        return None if row is None else str(row[0])

    def count(self, table: str) -> int:
        allowed = {
            r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if table not in allowed:
            raise KeyError(table)
        return int(self.con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])  # noqa: S608
