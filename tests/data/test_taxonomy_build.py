"""P4: deterministic taxonomy build, counts, FK integrity, contiguous bands, read-only access."""

import sqlite3
import uuid
from pathlib import Path

import numpy as np
import pytest

from proebezeit.data import tables
from proebezeit.data.embed_index import LabelIndex
from proebezeit.data.esco_import import read_esco
from proebezeit.data.hashing import canonical_json, sha256_canonical, sha256_file
from proebezeit.data.taxonomy import Taxonomy
from proebezeit.data.taxonomy_build import build
from proebezeit.data.workspace import Workspaces

FIX = Path(__file__).parent / "fixtures" / "esco"
OCC = "http://data.europa.eu/esco/occupation/"
S = "http://data.europa.eu/esco/skill/"


def test_same_inputs_same_file_hash(tmp_path: Path) -> None:
    esco = read_esco(FIX)
    a, b = tmp_path / "a.db", tmp_path / "b.db"
    assert build(esco, a) == build(esco, b)
    assert sha256_file(a) == sha256_file(b)


def test_counts_and_derived_tables(tmp_path: Path) -> None:
    db = tmp_path / "t.db"
    build(read_esco(FIX), db)
    tx = Taxonomy(db)
    try:
        assert tx.count("esco_occupation") == 4
        assert tx.count("esco_skill") == 4
        assert tx.count("esco_occ_skill") == 7  # 9 rows - unknown o9 - merged duplicate (o2, s1)
        assert tx.stage_occupations("sw_development") == [OCC + "o1", OCC + "o2"]
        # s1 essential for o1 and o2 (duplicate optional row loses), s2 for both -> both >= 50 %
        assert tx.stage_essential_skills("sw_development") == [S + "s1", S + "s2"]
        assert tx.stage_essential_skills("sw_testing_review") == [S + "s3"]
        assert tx.meta()["esco_version"] == "1.2.1"
        assert tx.occupation_label(OCC + "o1", "de") == "Softwareentwickler/Softwareentwicklerin"
        assert tx.count("stage") == 18
        with pytest.raises(KeyError):
            tx.count("nope; DROP TABLE meta")
    finally:
        tx.close()


def test_db_is_read_only(tmp_path: Path) -> None:
    db = tmp_path / "t.db"
    build(read_esco(FIX), db)
    tx = Taxonomy(db)
    try:
        with pytest.raises(sqlite3.OperationalError):
            tx.con.execute("DELETE FROM meta")
    finally:
        tx.close()


def test_foreign_keys_hold(tmp_path: Path) -> None:
    db = tmp_path / "t.db"
    build(read_esco(FIX), db)
    con = sqlite3.connect(db)
    try:
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        con.close()


def test_missing_esco_files_reported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="occupations_en.csv"):
        read_esco(tmp_path)


@pytest.mark.parametrize("rule_set", tables.RULE_SETS)
def test_bands_contiguous_from_zero_to_infinity(rule_set: str) -> None:
    bands = tables.bands(rule_set)
    assert bands[0].min_months == 0 and bands[-1].max_months is None
    for prev, nxt in zip(bands, bands[1:], strict=False):
        assert prev.max_months is not None and nxt.min_months == prev.max_months + 1


def test_canonical_json_rules() -> None:
    assert canonical_json({"b": 1, "a": "ü"}) == '{"a":"ü","b":1}'.encode()
    with pytest.raises(TypeError):
        canonical_json({"x": 0.5})
    assert sha256_canonical({"a": 1}) == sha256_canonical({"a": 1})


def test_workspaces(tmp_path: Path) -> None:
    ws = Workspaces(tmp_path)
    wid = ws.create()
    assert uuid.UUID(wid).version == 4 and ws.list() == [wid]
    assert (ws.path(wid) / "exports").is_dir()
    for bad in ("../etc", "not-a-uuid", str(uuid.uuid1())):
        with pytest.raises(ValueError):
            ws.path(bad)
    ws.delete(wid)
    assert ws.list() == []


def test_label_index_with_fake_encoder(tmp_path: Path) -> None:
    vocab = ["developer", "tester", "teacher"]

    def enc(texts: list[str]) -> np.ndarray:
        return np.array([[float(w in t) for w in vocab] for t in texts], dtype=np.float32)

    idx = LabelIndex.build(
        [
            (OCC + "o1", "software developer"),
            (OCC + "o1", "developer"),
            (OCC + "o3", "software tester"),
            (OCC + "o4", "teacher"),
        ],
        enc,
    )
    idx.save(tmp_path / "ix")
    back = LabelIndex.load(tmp_path / "ix")
    hits = back.search("senior developer", enc, k=2)
    assert hits[0][0] == OCC + "o1" and len({u for u, _ in hits}) == 2
