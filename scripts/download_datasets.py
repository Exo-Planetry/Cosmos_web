"""Download missing or refreshable official datasets using SafeExtractor.

Supports:
  --dry-run        Show what would be fetched without network access
  --missing-only   Only fetch datasets whose local snapshot does not exist
  --offline        Never touch the network; report local cache status
  --max-mb N       Maximum single download size in MB
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipelines.extract.safe_extractor import SafeExtractor, load_source_registry


def main() -> int:
    parser = argparse.ArgumentParser(description="Safely fetch official scientific datasets.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--missing-only", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--max-mb", type=int, default=100)
    parser.add_argument("--source", action="append", help="Specific source_id(s) to check/fetch.")
    args = parser.parse_args()

    registry = load_source_registry()
    extractor = SafeExtractor(
        registry=registry,
        max_download_bytes=args.max_mb * 1024 * 1024,
        offline=args.offline,
    )
    results = []
    for sid, cfg in registry["sources"].items():
        if args.source and sid not in args.source:
            continue
        if not cfg.get("enabled"):
            results.append({"source_id": sid, "status": "disabled"})
            continue
        if cfg.get("type") != "tap":
            local = extractor.resolve_local_snapshot(sid)
            results.append({
                "source_id": sid,
                "status": "local_present" if local else "api_or_on_demand",
                "path": str(local.relative_to(ROOT)) if local else None,
            })
            continue
        local = extractor.resolve_local_snapshot(sid)
        if args.missing_only and local:
            results.append({"source_id": sid, "status": "cached_local_present", "path": str(local.relative_to(ROOT))})
            continue
        dest = ROOT / "data" / "raw" / cfg.get("module", "catalog") / f"{sid}.csv"
        url = cfg["endpoint"]
        table = cfg.get("table")
        params = {"query": f"select * from {table}", "format": cfg.get("format", "csv")} if table else None
        res = extractor.fetch_to_file(sid, url, dest, params=params, dry_run=args.dry_run)
        results.append(res.__dict__)

    print(json.dumps(results, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
