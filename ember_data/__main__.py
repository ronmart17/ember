"""Entry point: python -m ember_data [--force] [--data-dir PATH]"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from ember_data.cache import build_cache
from ember_data.config import STL_DATA_DIR

NO_DATA = """
The GRID match data is not here:
  {folder}
  Missing: {missing}

It is not part of Ember: its licence only lets hackathon participants use it. Either
  1. put the hackathon's GRID data starter repository in that folder, or
  2. say where yours is:   {set_folder}
or try Ember without it:  {script} --demo
"""


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Build Ember data cache from GRID data")
    parser.add_argument("--force", action="store_true", help="Rebuild even if fingerprint matches")
    parser.add_argument("--data-dir", type=Path, default=None, help=f"GRID data root (default: {STL_DATA_DIR})")
    args = parser.parse_args()

    data_dir = args.data_dir or STL_DATA_DIR
    missing = [f for f in ("lol/series.csv", "meta/games.csv", "meta/rosters.csv") if not (data_dir / f).exists()]
    if missing:
        windows = os.name == "nt"
        example = r'$env:STL_DATA_DIR = "C:\path\to\stl-hackathon-2026-grid-starter"'
        print(
            NO_DATA.format(
                folder=data_dir.resolve(),
                missing=", ".join(missing),
                set_folder=example if windows else "export STL_DATA_DIR=/path/to/stl-hackathon-2026-grid-starter",
                script="scripts/dev.ps1" if windows else "scripts/dev.sh",
            ),
            file=sys.stderr,
        )
        sys.exit(1)

    cache_dir = build_cache(data_dir, force=args.force)
    print(f"\nCache ready at: {cache_dir}")


if __name__ == "__main__":
    main()
