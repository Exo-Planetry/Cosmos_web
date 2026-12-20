"""Idempotently seed the local COSMOS database from verified local ETL datasets."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipelines.orchestration.runner import run_pipeline


def main() -> int:
    res = run_pipeline(module="all", dry_run=False)
    print("Database seeded from verified local datasets.")
    for k, v in res.get("results", {}).items():
        print(f"  module={k}: {list(v.keys())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
