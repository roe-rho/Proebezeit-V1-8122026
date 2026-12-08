"""Deterministic build of ``local_taxonomy.db`` from ESCO CSVs + the packaged seed CSVs (docs/03 §7).

Determinism: rows are inserted in sorted order, no timestamps are stored (``meta`` holds input hashes
instead of ``built_at``), and the file is written once with a fixed page size and journal mode.
The same inputs on the same SQLite version give the same file bytes (tested).

Derived tables (DECISION_LOG, "default - adjustable"):
- ``stage_occupation`` / ``role_category_esco``: every ESCO occupation whose ISCO-08 unit group is
  mapped to the stage / role category in ``stage_isco`` / ``role_category_isco``.
- ``stage_essential_skill``: skills that are *essential* for at least ``ESSENTIAL_SHARE_PPM`` (50 %)
  of the stage's occupations.
"""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from proebezeit.data import tables
from proebezeit.data.esco_import import ESCO_VERSION, EscoData
from proebezeit.data.hashing import sha256_canonical

ESSENTIAL_SHARE_PPM = 500_000  # 50 %

DDL = """
PRAGMA foreign_keys = ON;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE esco_occupation (uri TEXT PRIMARY KEY, isco08 TEXT NOT NULL,
  label_en TEXT NOT NULL, label_de TEXT NOT NULL);
CREATE TABLE esco_occupation_alt (uri TEXT NOT NULL REFERENCES esco_occupation(uri),
  lang TEXT NOT NULL CHECK (lang IN ('de','en')), label TEXT NOT NULL);
CREATE TABLE esco_skill (uri TEXT PRIMARY KEY, skill_type TEXT,
  label_en TEXT NOT NULL, label_de TEXT NOT NULL);
CREATE TABLE esco_skill_alt (uri TEXT NOT NULL REFERENCES esco_skill(uri),
  lang TEXT NOT NULL CHECK (lang IN ('de','en')), label TEXT NOT NULL);
CREATE TABLE esco_occ_skill (occ_uri TEXT NOT NULL REFERENCES esco_occupation(uri),
  skill_uri TEXT NOT NULL REFERENCES esco_skill(uri),
  relation TEXT NOT NULL CHECK (relation IN ('essential','optional')),
  PRIMARY KEY (occ_uri, skill_uri));
CREATE TABLE role_category (id TEXT PRIMARY KEY CHECK (id GLOB 'rc_*'),
  label_en TEXT NOT NULL, label_de TEXT NOT NULL, pen TEXT NOT NULL, version TEXT NOT NULL);
CREATE TABLE role_category_isco (role_category_id TEXT NOT NULL REFERENCES role_category(id),
  isco08 TEXT NOT NULL, PRIMARY KEY (role_category_id, isco08));
CREATE TABLE role_category_esco (role_category_id TEXT REFERENCES role_category(id),
  occ_uri TEXT REFERENCES esco_occupation(uri), PRIMARY KEY (role_category_id, occ_uri));
CREATE TABLE keyword (id INTEGER PRIMARY KEY, role_category_id TEXT NOT NULL REFERENCES role_category(id),
  lang TEXT NOT NULL CHECK (lang IN ('de','en')), keyword TEXT NOT NULL, version TEXT NOT NULL,
  UNIQUE (role_category_id, lang, keyword));
CREATE TABLE industry (id TEXT PRIMARY KEY, label_en TEXT NOT NULL, label_de TEXT NOT NULL,
  service_dist TEXT NOT NULL CHECK (service_dist IN ('deterministic','lognormal','exponential')),
  version TEXT NOT NULL);
CREATE TABLE stage (id TEXT PRIMARY KEY, industry_id TEXT NOT NULL REFERENCES industry(id),
  label_en TEXT NOT NULL, label_de TEXT NOT NULL,
  position INTEGER NOT NULL CHECK (position BETWEEN 1 AND 6),
  is_default INTEGER NOT NULL CHECK (is_default IN (0,1)), pen TEXT NOT NULL, version TEXT NOT NULL,
  UNIQUE (industry_id, position));
CREATE TABLE stage_isco (stage_id TEXT NOT NULL REFERENCES stage(id), isco08 TEXT NOT NULL,
  PRIMARY KEY (stage_id, isco08));
CREATE TABLE stage_occupation (stage_id TEXT REFERENCES stage(id),
  occ_uri TEXT REFERENCES esco_occupation(uri), PRIMARY KEY (stage_id, occ_uri));
CREATE TABLE stage_essential_skill (stage_id TEXT REFERENCES stage(id),
  skill_uri TEXT REFERENCES esco_skill(uri), PRIMARY KEY (stage_id, skill_uri));
CREATE TABLE role_stage_map (role_category_id TEXT REFERENCES role_category(id),
  stage_id TEXT REFERENCES stage(id), version TEXT NOT NULL, PRIMARY KEY (role_category_id, stage_id));
CREATE TABLE experience_rule (rule_set TEXT NOT NULL CHECK (rule_set IN ('off-v1','mild-v1','steep-v1')),
  min_months INTEGER NOT NULL, max_months INTEGER,
  factor_milli INTEGER NOT NULL CHECK (factor_milli BETWEEN 500 AND 2000),
  PRIMARY KEY (rule_set, min_months));
CREATE TABLE rule_constant (rule_set TEXT PRIMARY KEY, novice_factor_milli INTEGER NOT NULL,
  eligible_min_months INTEGER NOT NULL);
CREATE TABLE employment_weight (employment_type TEXT PRIMARY KEY, weight_milli INTEGER NOT NULL);
CREATE TABLE industry_suggestion_weight (role_category_id TEXT REFERENCES role_category(id),
  industry_id TEXT REFERENCES industry(id), weight_milli INTEGER NOT NULL,
  PRIMARY KEY (role_category_id, industry_id));
CREATE TABLE heading_lexicon (lang TEXT NOT NULL, heading TEXT NOT NULL, section TEXT NOT NULL,
  PRIMARY KEY (lang, heading));
"""


def _int_or_none(v: str) -> int | None:
    return int(v) if v.strip() else None


def _seed_rows() -> dict[str, list[tuple[object, ...]]]:
    t = tables.load
    return {
        "industry": sorted(
            (r["id"], r["label_en"], r["label_de"], r["service_dist"], r["version"])
            for r in t("industry")
        ),
        "stage": sorted(
            (
                r["id"],
                r["industry_id"],
                r["label_en"],
                r["label_de"],
                int(r["position"]),
                int(r["is_default"]),
                r["pen"],
                r["version"],
            )
            for r in t("stage")
        ),  # fmt: skip
        "stage_isco": sorted((r["stage_id"], r["isco08"]) for r in t("stage_isco")),
        "role_category": sorted(
            (r["id"], r["label_en"], r["label_de"], r["pen"], r["version"])
            for r in t("role_category")
        ),
        "role_category_isco": sorted(
            (r["role_category_id"], r["isco08"]) for r in t("role_category_isco")
        ),
        "role_stage_map": sorted(
            (r["role_category_id"], r["stage_id"], r["version"]) for r in t("role_stage_map")
        ),
        "keyword": [
            (i, *k)
            for i, k in enumerate(
                sorted(
                    (r["role_category_id"], r["lang"], r["keyword"], r["version"])
                    for r in t("keyword")
                ),
                start=1,
            )
        ],
        "experience_rule": sorted(
            (
                r["rule_set"],
                int(r["min_months"]),
                _int_or_none(r["max_months"]),
                int(r["factor_milli"]),
            )
            for r in t("experience_rule")
        ),  # fmt: skip
        "rule_constant": sorted(
            (r["rule_set"], int(r["novice_factor_milli"]), int(r["eligible_min_months"]))
            for r in t("rule_constant")
        ),
        "employment_weight": sorted(
            (r["employment_type"], int(r["weight_milli"])) for r in t("employment_weight")
        ),
        "industry_suggestion_weight": sorted(
            (r["role_category_id"], r["industry_id"], int(r["weight_milli"]))
            for r in t("industry_suggestion_weight")
        ),
        "heading_lexicon": sorted(
            (r["lang"], r["heading"], r["section"]) for r in t("heading_lexicon")
        ),
    }


def derive(
    esco: EscoData, seed: dict[str, list[tuple[object, ...]]]
) -> dict[str, list[tuple[object, ...]]]:
    by_isco: dict[str, list[str]] = defaultdict(list)
    for uri, isco, _en, _de in esco.occupations:
        by_isco[isco].append(uri)
    stage_occ = sorted(
        {(str(sid), uri) for sid, isco in seed["stage_isco"] for uri in by_isco.get(str(isco), [])}
    )
    rc_occ = sorted(
        {(str(rc), uri) for rc, isco in seed["role_category_isco"]
         for uri in by_isco.get(str(isco), [])}
    )  # fmt: skip
    essential: dict[str, set[str]] = defaultdict(set)
    for occ, skill, rel in esco.relations:
        if rel == "essential":
            essential[occ].add(skill)
    occ_of_stage: dict[str, list[str]] = defaultdict(list)
    for sid, uri in stage_occ:
        occ_of_stage[sid].append(uri)
    ses: list[tuple[object, ...]] = []
    for sid in sorted(occ_of_stage):
        occs = occ_of_stage[sid]
        counts = Counter(s for o in occs for s in essential.get(o, ()))
        for skill in sorted(counts):
            if counts[skill] * 1_000_000 >= ESSENTIAL_SHARE_PPM * len(occs):
                ses.append((sid, skill))
    return {
        "stage_occupation": list(stage_occ),
        "role_category_esco": list(rc_occ),
        "stage_essential_skill": ses,
    }


_ORDER = (
    "industry", "stage", "stage_isco", "role_category", "role_category_isco", "keyword",
    "role_stage_map", "experience_rule", "rule_constant", "employment_weight",
    "industry_suggestion_weight", "heading_lexicon",
)  # fmt: skip


def build(esco: EscoData, out: Path) -> str:
    """Write the database to ``out`` (replaced if present). Returns the input hash stored in meta."""
    seed = _seed_rows()
    derived = derive(esco, seed)
    input_hash = sha256_canonical(
        {
            "esco": [list(map(list, x)) for x in (esco.occupations, esco.occupation_alt,
                                                  esco.skills, esco.skill_alt, esco.relations)],
            "seed": {k: [list(r) for r in v] for k, v in seed.items()},
        }
    )  # fmt: skip
    tmp = out.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    try:
        con.execute("PRAGMA page_size = 4096")
        con.execute("PRAGMA journal_mode = DELETE")
        con.executescript(DDL)
        with con:
            meta = [
                ("esco_version", ESCO_VERSION),
                ("essential_share_ppm", str(ESSENTIAL_SHARE_PPM)),
                ("input_sha256", input_hash),
                ("schema", "taxonomy-v1"),
            ]
            con.executemany("INSERT INTO meta VALUES (?,?)", meta)
            con.executemany("INSERT INTO esco_occupation VALUES (?,?,?,?)", esco.occupations)
            con.executemany("INSERT INTO esco_occupation_alt VALUES (?,?,?)", esco.occupation_alt)
            con.executemany("INSERT INTO esco_skill VALUES (?,?,?,?)", esco.skills)
            con.executemany("INSERT INTO esco_skill_alt VALUES (?,?,?)", esco.skill_alt)
            con.executemany("INSERT INTO esco_occ_skill VALUES (?,?,?)", esco.relations)
            for name in _ORDER:
                rows = seed[name]
                if rows:
                    marks = ",".join("?" * len(rows[0]))
                    con.executemany(f"INSERT INTO {name} VALUES ({marks})", rows)  # noqa: S608
            for name, rows in derived.items():
                if rows:
                    marks = ",".join("?" * len(rows[0]))
                    con.executemany(f"INSERT INTO {name} VALUES ({marks})", rows)  # noqa: S608
        bad = con.execute("PRAGMA foreign_key_check").fetchall()
        if bad:
            raise ValueError(f"foreign key violations: {bad[:5]}")
    finally:
        con.close()
    tmp.replace(out)
    return input_hash
