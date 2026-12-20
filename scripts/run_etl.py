"""Execute modular COSMOS / HEES ETL pipelines.

Examples:
  python scripts/run_etl.py --module catalog
  python scripts/run_etl.py --module detection
  python scripts/run_etl.py --module habitability
  python scripts/run_etl.py --module biosignatures
  python scripts/run_etl.py --module solar-system
  python scripts/run_etl.py --all
  python scripts/run_etl.py --all --dry-run
"""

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
    parser = argparse.ArgumentParser(description="Run COSMOS scientific ETL pipeline.")
    parser.add_argument(
        "--module",
        choices=["catalog", "detection", "habitability", "biosignatures", "solar-system", "all"],
        default="all",
        help="ETL module to execute.",
    )
    parser.add_argument("--all", action="store_true", help="Run all ETL modules.")
    parser.add_argument("--dry-run", action="store_true", help="Validate/transform without writing DB or processed files.")
    args = parser.parse_args()

    target = "all" if args.all else args.module
    result = run_pipeline(module=target, dry_run=args.dry_run)

    out_path = ROOT / "reports" / "data_quality" / "last_etl_run.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")

    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
