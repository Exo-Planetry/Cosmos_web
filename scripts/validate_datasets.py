"""Validate local datasets against the source registry schema and scientific rules."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipelines.extract.safe_extractor import load_source_registry
from pipelines.transform.cleaning import clean_catalog_dataframe, read_scientific_csv
from pipelines.validation.validator import validate_scientific_df


def main() -> int:
    registry = load_source_registry()
    sources = registry["sources"]
    report: dict[str, dict] = {}
    all_passed = True

    for sid, cfg in sources.items():
        snap = cfg.get("local_snapshot")
        if not snap:
            continue
        path = ROOT / snap
        if not path.exists():
            report[sid] = {"status": "missing_local_snapshot", "path": snap}
            all_passed = False
            continue
        if path.suffix.lower() != ".csv":
            report[sid] = {"status": "present_non_csv", "path": snap, "size_bytes": path.stat().st_size}
            continue

        comment = None if sid in ("phl_hwc", "nasa_atmospheres_spectra", "nasa_jwst_obs_summary") else "#"
        df = read_scientific_csv(path, comment=comment)
        cleaned, clean_rep = clean_catalog_dataframe(df, snake_case=True)
        req = [c.lower() for c in cfg.get("required_columns", [])]
        pks = [c.lower() for c in cfg.get("primary_key", [])]
        _, _, vres = validate_scientific_df(
            cleaned, dataset_name=sid, required_columns=req, primary_key_cols=pks, save_quarantine=False
        )
        all_passed = all_passed and vres.passed
        report[sid] = {"status": "ok" if vres.passed else "failed", "cleaning": clean_rep, "validation": vres.to_dict()}

    out_path = ROOT / "reports" / "data_quality" / "validation_summary.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Validated {len(report)} local sources. all_passed={all_passed}")
    for sid, info in report.items():
        val = info.get("validation", {})
        print(f"  {sid}: {info['status']} (valid={val.get('rows_valid', 'N/A')}, quarantined={val.get('rows_quarantined', 'N/A')}, flagged={val.get('rows_flagged', 'N/A')})")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
