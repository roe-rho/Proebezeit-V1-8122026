"""Build data/local_taxonomy.db from the ESCO v1.2.1 CSV download + packaged seed tables.

Usage:  .venv\\Scripts\\python scripts/build_taxonomy.py [--esco data/esco/v1.2.1] [--out data/local_taxonomy.db]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from proebezeit.data.esco_import import read_esco
from proebezeit.data.hashing import sha256_file
from proebezeit.data.taxonomy import Taxonomy
from proebezeit.data.taxonomy_build import build


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--esco", type=Path, default=Path("data/esco/v1.2.1"))
    ap.add_argument("--out", type=Path, default=Path("data/local_taxonomy.db"))
    a = ap.parse_args(argv)
    try:
        esco = read_esco(a.esco)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 2
    a.out.parent.mkdir(parents=True, exist_ok=True)
    build(esco, a.out)
    tx = Taxonomy(a.out)
    try:
        for t in (
            "esco_occupation",
            "esco_skill",
            "esco_occ_skill",
            "stage_occupation",
            "stage_essential_skill",
            "role_category_esco",
        ):
            print(f"{t:24s} {tx.count(t):>8d}")
    finally:
        tx.close()
    print(f"sha256 {sha256_file(a.out)}  {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
