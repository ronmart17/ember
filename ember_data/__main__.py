"""Entry point: python -m ember_data [--force] [--data-dir PATH]"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from ember_data.cache import build_cache
from ember_data.config import STL_DATA_DIR


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Build Ember data cache from GRID data")
    parser.add_argument("--force", action="store_true", help="Rebuild even if fingerprint matches")
    parser.add_argument("--data-dir", type=Path, default=None, help=f"GRID data root (default: {STL_DATA_DIR})")
    args = parser.parse_args()

    data_dir = args.data_dir or STL_DATA_DIR
    if not (data_dir / "lol" / "series.csv").exists():
        print(f"ERROR: GRID data not found at {data_dir.resolve()}", file=sys.stderr)
        print("Set STL_DATA_DIR or use --data-dir", file=sys.stderr)
        sys.exit(1)

    cache_dir = build_cache(data_dir, force=args.force)
    print(f"\nCache ready at: {cache_dir}")


if __name__ == "__main__":
    main()
