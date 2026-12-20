"""Generate reproducible EDA reports and summary charts from processed datasets."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipelines.analytics.eda import generate_eda_reports


def main() -> int:
    summary = generate_eda_reports()
    print("Generated EDA summary: reports/eda/eda_summary.json")
    print(f"Modules analyzed: {list(summary['modules'].keys())}")
    print(f"Figures created: {len(summary['figures'])}")
    for f in summary["figures"]:
        print(f"  {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
