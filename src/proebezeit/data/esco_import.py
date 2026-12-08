"""Read the ESCO v1.2.1 CSV download (classification, de + en) into plain rows.

Expected files in ``esco_dir`` (names as in the official CSV download):
``occupations_en.csv``, ``occupations_de.csv``, ``skills_en.csv``, ``skills_de.csv``,
``occupationSkillRelations_en.csv``. Only the columns listed below are read.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

ESCO_VERSION = "1.2.1"
REQUIRED = (
    "occupations_en.csv",
    "occupations_de.csv",
    "skills_en.csv",
    "skills_de.csv",
    "occupationSkillRelations_en.csv",
)


@dataclass(frozen=True)
class EscoData:
    occupations: list[tuple[str, str, str, str]]  # uri, isco08, label_en, label_de
    occupation_alt: list[tuple[str, str, str]]  # uri, lang, label
    skills: list[tuple[str, str, str, str]]  # uri, skill_type, label_en, label_de
    skill_alt: list[tuple[str, str, str]]
    relations: list[tuple[str, str, str]]  # occ_uri, skill_uri, relation


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _alts(cell: str) -> list[str]:
    return sorted({a.strip() for a in cell.splitlines() if a.strip()})


def missing_files(esco_dir: Path) -> list[str]:
    return [n for n in REQUIRED if not (esco_dir / n).is_file()]


def read_esco(esco_dir: Path) -> EscoData:
    miss = missing_files(esco_dir)
    if miss:
        raise FileNotFoundError(
            f"ESCO {ESCO_VERSION} CSV files missing in {esco_dir}: {', '.join(miss)} "
            "(download them from the ESCO portal, see README)"
        )
    occ_en = {r["conceptUri"]: r for r in _rows(esco_dir / "occupations_en.csv")}
    occ_de = {r["conceptUri"]: r for r in _rows(esco_dir / "occupations_de.csv")}
    sk_en = {r["conceptUri"]: r for r in _rows(esco_dir / "skills_en.csv")}
    sk_de = {r["conceptUri"]: r for r in _rows(esco_dir / "skills_de.csv")}

    occupations, occ_alt = [], []
    for uri in sorted(occ_en):
        en, de = occ_en[uri], occ_de.get(uri, {})
        occupations.append(
            (uri, en["iscoGroup"].strip(), en["preferredLabel"].strip(),
             de.get("preferredLabel", "").strip() or en["preferredLabel"].strip())
        )  # fmt: skip
        occ_alt += [(uri, "en", a) for a in _alts(en.get("altLabels", ""))]
        occ_alt += [(uri, "de", a) for a in _alts(de.get("altLabels", ""))]

    skills, sk_alt = [], []
    for uri in sorted(sk_en):
        en, de = sk_en[uri], sk_de.get(uri, {})
        skills.append(
            (uri, en.get("skillType", "").strip(), en["preferredLabel"].strip(),
             de.get("preferredLabel", "").strip() or en["preferredLabel"].strip())
        )  # fmt: skip
        sk_alt += [(uri, "en", a) for a in _alts(en.get("altLabels", ""))]
        sk_alt += [(uri, "de", a) for a in _alts(de.get("altLabels", ""))]

    rel: dict[tuple[str, str], str] = {}
    for r in _rows(esco_dir / "occupationSkillRelations_en.csv"):
        key = (r["occupationUri"], r["skillUri"])
        kind = r["relationType"].strip().lower()
        if key[0] in occ_en and key[1] in sk_en and kind in ("essential", "optional"):
            if rel.get(key) != "essential":  # essential wins over a duplicate optional row
                rel[key] = kind
    rels = sorted((o, s, k) for (o, s), k in rel.items())
    return EscoData(occupations, sorted(set(occ_alt)), skills, sorted(set(sk_alt)), rels)
