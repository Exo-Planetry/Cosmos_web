"""Refresh catalog and detection modules from local snapshots (or online TAP if --fetch is passed)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipelines.orchestration.runner import run_pipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh COSMOS exoplanet and TESS catalogs.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    cat = run_pipeline(module="catalog", dry_run=args.dry_run)
    det = run_pipeline(module="detection", dry_run=args.dry_run)
    print(json.dumps({"catalog": cat, "detection": det}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
