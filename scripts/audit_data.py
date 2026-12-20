"""Recursive scientific dataset inventory & data quality audit for data/.

Generates:
  - data/metadata/dataset_inventory.json
  - data/metadata/dataset_inventory.csv
  - data/metadata/data_quality_summary.json
  - data/metadata/source_registry.json
  - docs/data_engineering/02_dataset_inventory.md

Usage:
  python scripts/audit_data.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
META_DIR = DATA_DIR / "metadata"
DOC_PATH = ROOT / "docs" / "data_engineering" / "02_dataset_inventory.md"

SKIP_DIRS = {"metadata", "staging", "processed", "training", "cache", "quarantine", "__pycache__"}

DOMAIN_HINTS = {
    "habitable": "habitability",
    "hwc": "habitability",
    "kepler": "detection_transit_ml",
    "koi": "detection_transit_ml",
    "tce": "detection_transit_ml",
    "fpwg": "detection_vetting",
    "transit": "detection_transit",
    "toi": "detection_transit",
    "k2": "detection_transit",
    "kelt": "detection_transit",
    "xo_": "detection_transit",
    "directimaging": "detection_direct_imaging",
    "direct_imaging": "detection_direct_imaging",
    "ml_": "detection_microlensing",
    "microlensing": "detection_microlensing",
    "stellarhosts": "catalog_stellar_hosts",
    "pscomppars": "catalog_exoplanets_composite",
    "ps_": "catalog_planetary_systems",
    "table_observations": "biosignatures_spectroscopy_summary",
    "table.csv": "biosignatures_spectroscopy",
}

KNOWN_CONSUMERS = {
    "data/reference/transit_catalog.csv": [
        "app/db/seed.py:seed_reference()",
        "app/services/exoplanet_archive.py:predict_transit_ephemeris()",
    ],
    "data/reference/direct_imaging_catalog.csv": [
        "app/services/exoplanet_archive.py:load_local_reference_method('direct_imaging')",
    ],
    "data/reference/microlensing_catalog.csv": [
        "app/services/exoplanet_archive.py:load_local_reference_method('microlensing')",
    ],
}

PK_CANDIDATES = [
    "pl_name",
    "kepoi_name",
    "kepid",
    "tce_plnt_num",
    "toi",
    "tid",
    "hostname",
    "P_NAME",
    "plntname",
    "name",
    "objectid",
    "planet_name",
    "epic_hostname",
    "tic_id",
]

DATE_RE = re.compile(r"(\d{4})\.(\d{2})\.(\d{2})_(\d{2})\.(\d{2})\.(\d{2})")
UNIT_KEYWORDS = {
    "orbper": "days",
    "period": "days",
    "orbsmax": "AU",
    "rade": "R_earth",
    "radj": "R_jup",
    "prad": "R_earth",
    "bmasse": "M_earth",
    "masse": "M_earth",
    "massj": "M_jup",
    "dens": "g/cm^3",
    "eqt": "K",
    "teq": "K",
    "teff": "K",
    "steff": "K",
    "insol": "S_earth",
    "trandep": "percent_or_ppm_verify_header",
    "depth": "ppm_verify_header",
    "trandur": "hours",
    "duration": "hours",
    "rvamp": "m/s",
    "st_rad": "R_sun",
    "srad": "R_sun",
    "st_mass": "M_sun",
    "smass": "M_sun",
    "st_lum": "log10(L/L_sun)",
    "st_age": "Gyr",
    "st_met": "dex",
    "sy_dist": "pc",
    "dist": "pc",
    "ra": "deg",
    "dec": "deg",
    "angsep": "arcsec",
    "wavel": "um",
    "centralwavelng": "um",
}


def human_size(num_bytes: int) -> str:
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024 or unit == "GB":
            return f"{val:.2f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024
    return f"{num_bytes} B"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_csv_comments(path: Path) -> tuple[int, list[str], dict[str, str], str | None]:
    """Read leading # comment lines commonly produced by NASA Exoplanet Archive."""
    comment_count = 0
    header_lines: list[str] = []
    col_descriptions: dict[str, str] = {}
    table_hint: str | None = None
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if not line.startswith("#"):
                break
            comment_count += 1
            stripped = line[1:].strip()
            if len(header_lines) < 30:
                header_lines.append(stripped)
            if "COLUMN " in stripped:
                m = re.match(r"COLUMN\s+([A-Za-z0-9_]+):\s*(.+)", stripped)
                if m:
                    col_descriptions[m.group(1)] = m.group(2).strip()
            if stripped.lower().startswith("this file was produced by"):
                table_hint = stripped
    return comment_count, header_lines, col_descriptions, table_hint


def infer_domain(rel_path: str) -> str:
    low = rel_path.lower()
    for key, domain in DOMAIN_HINTS.items():
        if key in low:
            return domain
    return "general_astronomy"


def infer_source(rel_path: str, table_hint: str | None, header_lines: list[str]) -> tuple[str, str]:
    low = rel_path.lower()
    joined = " ".join(header_lines).lower()
    if "nasa exoplanet archive" in joined or table_hint:
        return "NASA Exoplanet Archive (IPAC/Caltech)", "Public domain / NASA Open Data Policy (cite archive)"
    if "hwc" in low or "habitable" in low:
        return "PHL Habitable Worlds Catalog (UPR Arecibo)", "Open academic research use (cite PHL/UPR)"
    if "reference/" in low or "kepler/" in low or "transit surveys/" in low or "planetary systems/" in low:
        return "NASA Exoplanet Archive (verify header/provenance)", "Public domain / NASA Open Data Policy"
    return "Unknown", "Verify license before redistribution"


def infer_retrieval_date(path: Path) -> str:
    m = DATE_RE.search(path.name)
    if m:
        y, mo, d, hh, mm, ss = m.groups()
        return f"{y}-{mo}-{d}T{hh}:{mm}:{ss}Z"
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def detect_time_systems(cols: list[str], col_descs: dict[str, str]) -> list[str]:
    found = set()
    for c in cols:
        low = c.lower()
        desc = col_descs.get(c, "").lower()
        for ts in ("btjd", "bkjd", "bjd", "hjd", "mjd", "jd"):
            if re.search(rf"\b{ts}\b", low) or re.search(rf"\b{ts}\b", desc):
                found.add(ts.upper())
    return sorted(found)


def detect_units(cols: list[str], col_descs: dict[str, str]) -> dict[str, str]:
    units: dict[str, str] = {}
    for c in cols:
        low = c.lower()
        desc = col_descs.get(c, "")
        m = re.search(r"\[([^\]]+)\]", desc)
        if m:
            units[c] = m.group(1)
            continue
        for kw, unit in UNIT_KEYWORDS.items():
            if kw in low and c not in units:
                units[c] = unit
                break
    return dict(list(units.items())[:25])


def inspect_csv(path: Path, rel_path: str) -> dict[str, Any]:
    comment_count, header_lines, col_descs, table_hint = parse_csv_comments(path)
    # Detect delimiter cleanly from first non-comment line
    sample_line = ""
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if not line.startswith("#") and line.strip():
                sample_line = line
                break
    sep = "\t" if sample_line.count("\t") > sample_line.count(",") else ","

    try:
        df = pd.read_csv(
            path,
            comment="#",
            sep=sep,
            low_memory=False,
            on_bad_lines="warn",
        )
    except Exception as exc:
        return {
            "parse_error": str(exc),
            "comment_header_lines": comment_count,
            "table_hint": table_hint,
        }

    row_count, col_count = int(df.shape[0]), int(df.shape[1])
    total_cells = max(row_count * col_count, 1)
    missing_total = int(df.isna().sum().sum())
    missing_pct = round(missing_total / total_cells * 100.0, 2)

    cols = list(df.columns)
    dtypes = {str(c): str(df[c].dtype) for c in cols[:60]}
    col_missing_top = (
        df.isna().mean().sort_values(ascending=False).head(10).mul(100).round(2).to_dict()
        if col_count > 0
        else {}
    )
    exact_dupes = int(df.duplicated().sum()) if row_count > 0 else 0

    candidate_pks = [c for c in PK_CANDIDATES if c in df.columns]
    logical_dupes: dict[str, int] = {}
    unique_counts: dict[str, int] = {}
    for pk in candidate_pks[:6]:
        non_null = df[pk].dropna()
        unique_counts[pk] = int(non_null.nunique())
        logical_dupes[pk] = int(len(non_null) - non_null.nunique())

    # If both kepid & tce_plnt_num exist, compute composite unique count
    if "kepid" in df.columns and "tce_plnt_num" in df.columns:
        comp = df[["kepid", "tce_plnt_num"]].dropna()
        logical_dupes["(kepid,tce_plnt_num)"] = int(len(comp) - len(comp.drop_duplicates()))

    # Sample basic quality flags
    inf_cols = []
    for c in df.select_dtypes(include=["number"]).columns:
        s = df[c]
        if ((s == float("inf")) | (s == float("-inf"))).any():
            inf_cols.append(str(c))

    completeness_pct = round(100.0 - missing_pct, 2)
    quality_status = "good" if completeness_pct >= 70 and not inf_cols else "needs_cleaning"
    if row_count == 0:
        quality_status = "empty"

    return {
        "comment_header_lines": comment_count,
        "table_hint": table_hint,
        "delimiter": "tab" if sep == "\t" else "comma",
        "row_count": row_count,
        "column_count": col_count,
        "columns": cols[:120],
        "columns_truncated": max(0, len(cols) - 120),
        "schema_sample": dtypes,
        "missing_cells": missing_total,
        "missing_pct": missing_pct,
        "completeness_pct": completeness_pct,
        "top_missing_columns_pct": {str(k): float(v) for k, v in col_missing_top.items()},
        "exact_duplicate_rows": exact_dupes,
        "candidate_primary_keys": candidate_pks,
        "unique_id_counts": unique_counts,
        "logical_duplicate_counts": logical_dupes,
        "infinite_value_columns": inf_cols,
        "measurement_units_detected": detect_units(cols, col_descs),
        "time_systems_detected": detect_time_systems(cols, col_descs),
        "has_nasa_column_dictionary": len(col_descs) > 0,
        "nasa_column_dict_entries": len(col_descs),
        "data_quality": quality_status,
        "header_excerpt": header_lines[:6],
        "_col_descs_count": len(col_descs),
        "_header_lines": header_lines,
    }


def recommended_action(record: dict[str, Any], duplicate_of: str | None) -> str:
    if duplicate_of:
        return f"deduplicate/archive (byte-identical to {duplicate_of})"
    low = record["file_path"].lower()
    if low.endswith(".sav"):
        return "archive/keep (binary IDL/SPSS format; use sibling CSV hwc.csv for ETL)"
    if "data/reference/" in low:
        return "keep (legacy runtime snapshot) — migrate consumers to normalized DB seeded from PSCompPars"
    if "pscomppars" in low:
        return "keep & ingest (primary canonical confirmed exoplanets catalog)"
    if "stellarhosts" in low:
        return "keep & ingest (primary stellar hosts catalog)"
    if "cumulative" in low:
        return "keep & version for ML (Kepler KOI classification dataset)"
    if "toi_" in low:
        return "keep & ingest (TESS Objects of Interest snapshot)"
    if "hwc.csv" in low:
        return "keep & version as habitability proxy reference"
    if "ml_" in low:
        return "keep & clean (microlensing catalog)"
    if "directimaging" in low:
        return "keep & clean (direct imaging catalog)"
    if "table_observations_summary" in low or low.endswith("table.csv"):
        return "keep & inspect (atmospheric spectroscopy summary)"
    if "transit.csv" in low:
        return "keep & inspect (high-volume multi-solution transit catalog; prefer filtered DB view over duplicating CSVs)"
    if "q1_q17_dr25_tce" in low or "fpwg" in low or "koiapp" in low or "kep_conf_names" in low:
        return "keep (supplementary Kepler vetting/TCE/name cross-reference)"
    if "k2" in low or "keltp" in low or "xo_" in low:
        return "keep (supplementary transit survey catalog for entity resolution/cross-survey analysis)"
    return "keep & review"


def run_audit() -> dict[str, Any]:
    META_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    files: list[Path] = []
    for p in sorted(DATA_DIR.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = set(p.relative_to(DATA_DIR).parts[:-1])
        if rel_parts & SKIP_DIRS:
            continue
        files.append(p)

    seen_hashes: dict[str, str] = {}
    records: list[dict[str, Any]] = []
    total_bytes = 0
    domain_counter: Counter[str] = Counter()
    duplicate_pairs: list[dict[str, str]] = []

    for p in files:
        rel_path = p.relative_to(ROOT).as_posix()
        size = p.stat().st_size
        total_bytes += size
        digest = sha256_file(p)
        duplicate_of = seen_hashes.get(digest)
        if duplicate_of:
            duplicate_pairs.append({"file": rel_path, "duplicate_of": duplicate_of, "sha256": digest})
        else:
            seen_hashes[digest] = rel_path

        ext = p.suffix.lower().lstrip(".") or "unknown"
        domain = infer_domain(rel_path)
        domain_counter[domain] += 1

        rec: dict[str, Any] = {
            "file_path": rel_path,
            "file_name": p.name,
            "file_type": ext.upper(),
            "file_size_bytes": size,
            "file_size_human": human_size(size),
            "sha256": digest,
            "is_byte_duplicate": duplicate_of is not None,
            "duplicate_of": duplicate_of,
            "scientific_domain": domain,
            "retrieval_date": infer_retrieval_date(p),
            "existing_consumers": KNOWN_CONSUMERS.get(rel_path, []),
        }

        if ext in {"csv", "tsv", "txt", "dat"}:
            info = inspect_csv(p, rel_path)
            header_lines = info.pop("_header_lines", [])
            info.pop("_col_descs_count", None)
            src, lic = infer_source(rel_path, info.get("table_hint"), header_lines)
            rec["source"] = src
            rec["license"] = lic
            rec.update(info)
        elif ext == "sav":
            rec.update(
                {
                    "source": "PHL Habitable Worlds Catalog (UPR Arecibo) — binary archive",
                    "license": "Open academic research use (cite PHL/UPR)",
                    "row_count": None,
                    "column_count": None,
                    "data_quality": "binary_not_parsed_safely",
                    "note": "Binary SPSS/IDL .sav file intentionally NOT deserialized for security; use hwc.csv.",
                }
            )
        else:
            rec.update(
                {
                    "source": "Unknown",
                    "license": "Verify license",
                    "data_quality": "uninspected_format",
                }
            )

        rec["recommended_action"] = recommended_action(rec, duplicate_of)
        records.append(rec)

    # Write JSON inventory
    inventory_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_directory": "data/",
        "total_files": len(records),
        "total_bytes": total_bytes,
        "total_size_human": human_size(total_bytes),
        "byte_duplicate_files": duplicate_pairs,
        "domain_counts": dict(domain_counter),
        "datasets": records,
    }
    (META_DIR / "dataset_inventory.json").write_text(json.dumps(inventory_payload, indent=2), encoding="utf-8")

    # Write CSV inventory
    csv_fields = [
        "file_path",
        "file_name",
        "file_type",
        "file_size_bytes",
        "file_size_human",
        "row_count",
        "column_count",
        "missing_pct",
        "exact_duplicate_rows",
        "scientific_domain",
        "source",
        "retrieval_date",
        "is_byte_duplicate",
        "duplicate_of",
        "data_quality",
        "sha256",
        "recommended_action",
    ]
    with (META_DIR / "dataset_inventory.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=csv_fields)
        w.writeheader()
        for r in records:
            w.writerow({k: r.get(k) for k in csv_fields})

    # Write quality summary
    quality_summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_files": len(records),
        "total_size_human": human_size(total_bytes),
        "csv_files": sum(1 for r in records if r["file_type"] == "CSV"),
        "binary_files": sum(1 for r in records if r["file_type"] == "SAV"),
        "byte_duplicates_count": len(duplicate_pairs),
        "byte_duplicates": duplicate_pairs,
        "total_rows_across_csvs": sum(r.get("row_count") or 0 for r in records),
        "files_with_parse_errors": [r["file_path"] for r in records if r.get("parse_error")],
        "files_with_infinite_values": [
            {"file": r["file_path"], "columns": r.get("infinite_value_columns")}
            for r in records
            if r.get("infinite_value_columns")
        ],
        "files_with_exact_duplicates": [
            {"file": r["file_path"], "exact_duplicate_rows": r["exact_duplicate_rows"]}
            for r in records
            if (r.get("exact_duplicate_rows") or 0) > 0
        ],
        "files_with_high_missingness_gt_50pct": [
            {"file": r["file_path"], "missing_pct": r["missing_pct"]}
            for r in records
            if (r.get("missing_pct") or 0) > 50.0
        ],
        "by_quality_status": dict(Counter(r.get("data_quality", "unknown") for r in records)),
        "consumer_coverage": {
            "files_actively_used_by_app": [r["file_path"] for r in records if r.get("existing_consumers")],
            "files_unused_before_etl": [r["file_path"] for r in records if not r.get("existing_consumers")],
        },
    }
    (META_DIR / "data_quality_summary.json").write_text(json.dumps(quality_summary, indent=2), encoding="utf-8")

    # Write concise initial source registry JSON
    source_registry = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sources": [
            {
                "source_id": "nasa_pscomppars",
                "provider": "NASA Exoplanet Archive (IPAC/Caltech)",
                "type": "tap",
                "endpoint": "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
                "table": "pscomppars",
                "local_snapshot": next((r["file_path"] for r in records if "pscomppars" in r["file_path"].lower()), None),
                "storage": "postgresql_or_sqlite",
                "refresh_hours": 12,
                "primary_key": ["pl_name"],
                "required_columns": ["pl_name", "hostname"],
                "status": "local_present",
            },
            {
                "source_id": "nasa_stellarhosts",
                "provider": "NASA Exoplanet Archive (IPAC/Caltech)",
                "type": "tap",
                "endpoint": "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
                "table": "stellarhosts",
                "local_snapshot": next((r["file_path"] for r in records if "stellarhosts" in r["file_path"].lower()), None),
                "storage": "postgresql_or_sqlite",
                "refresh_hours": 24,
                "primary_key": ["hostname"],
                "required_columns": ["hostname"],
                "status": "local_present",
            },
            {
                "source_id": "nasa_kepler_koi",
                "provider": "NASA Exoplanet Archive (IPAC/Caltech)",
                "type": "tap",
                "endpoint": "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
                "table": "cumulative",
                "local_snapshot": next((r["file_path"] for r in records if "cumulative" in r["file_path"].lower()), None),
                "storage": "versioned_local_ml_dataset",
                "refresh_hours": 168,
                "primary_key": ["kepoi_name"],
                "required_columns": ["kepoi_name", "kepid", "koi_disposition"],
                "status": "local_present",
            },
            {
                "source_id": "nasa_tess_toi",
                "provider": "NASA Exoplanet Archive (IPAC/Caltech)",
                "type": "tap",
                "endpoint": "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
                "table": "toi",
                "local_snapshot": next((r["file_path"] for r in records if "toi_" in r["file_path"].lower()), None),
                "storage": "postgresql_or_sqlite",
                "refresh_hours": 12,
                "primary_key": ["toi"],
                "required_columns": ["toi", "tid"],
                "status": "local_present",
            },
            {
                "source_id": "nasa_microlensing",
                "provider": "NASA Exoplanet Archive (IPAC/Caltech)",
                "type": "tap",
                "endpoint": "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
                "table": "ml",
                "local_snapshot": next((r["file_path"] for r in records if "ml_" in r["file_path"].lower()), None),
                "storage": "local_snapshot_and_db",
                "refresh_hours": 168,
                "primary_key": ["pl_name"],
                "required_columns": ["pl_name"],
                "status": "local_present",
            },
            {
                "source_id": "nasa_direct_imaging",
                "provider": "NASA Exoplanet Archive (IPAC/Caltech)",
                "type": "local_snapshot",
                "endpoint": "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
                "local_snapshot": next((r["file_path"] for r in records if "directimaging" in r["file_path"].lower()), None),
                "storage": "local_snapshot_and_db",
                "refresh_hours": 168,
                "primary_key": ["pl_name"],
                "required_columns": ["pl_name"],
                "status": "local_present",
            },
            {
                "source_id": "phl_hwc",
                "provider": "PHL Habitable Worlds Catalog (UPR Arecibo)",
                "type": "local_reference",
                "endpoint": "https://phl.upr.edu/hwc/data",
                "local_snapshot": next((r["file_path"] for r in records if "hwc.csv" in r["file_path"].lower()), None),
                "storage": "versioned_local_reference",
                "refresh_hours": 168,
                "primary_key": ["P_NAME"],
                "required_columns": ["P_NAME"],
                "status": "local_present",
            },
            {
                "source_id": "nasa_atmospheres",
                "provider": "NASA Exoplanet Archive Atmospheric Spectroscopy",
                "type": "local_snapshot",
                "endpoint": "https://exoplanetarchive.ipac.caltech.edu/docs/atmospheres/atmospheres_home.html",
                "local_snapshot": next((r["file_path"] for r in records if "table_observations_summary" in r["file_path"].lower()), None),
                "storage": "metadata_local_spectra_on_demand",
                "refresh_hours": 24,
                "status": "local_present_verify_schema",
            },
            {
                "source_id": "jpl_horizons",
                "provider": "NASA JPL Solar System Dynamics",
                "type": "api",
                "endpoint": "https://ssd.jpl.nasa.gov/api/horizons.api",
                "storage": "response_cache",
                "refresh_hours": 12,
                "status": "api_on_demand",
            },
            {
                "source_id": "mast_caom",
                "provider": "STScI MAST",
                "type": "on_demand",
                "endpoint": "https://mast.stsci.edu/api/v0/invoke",
                "storage": "bounded_file_cache",
                "refresh_hours": 24,
                "status": "api_on_demand",
            },
            {
                "source_id": "simbad_tap",
                "provider": "CDS SIMBAD",
                "type": "api",
                "endpoint": "https://simbad.cds.unistra.fr/simbad/sim-tap/sync",
                "storage": "response_cache",
                "refresh_hours": 24,
                "status": "api_on_demand",
            },
            {
                "source_id": "esa_gaia",
                "provider": "ESA Gaia Archive",
                "type": "on_demand",
                "endpoint": "https://gea.esac.esa.int/tap-server/tap/sync",
                "storage": "targeted_api_queries",
                "refresh_hours": 168,
                "status": "not_yet_integrated_on_demand",
            },
        ],
    }
    (META_DIR / "source_registry.json").write_text(json.dumps(source_registry, indent=2), encoding="utf-8")

    # Write Markdown report
    lines = [
        "# 02 — Existing Dataset Inventory",
        "",
        f"Generated: `{inventory_payload['generated_at_utc']}`  ",
        f"Total files scanned: **{len(records)}**  ",
        f"Total footprint: **{human_size(total_bytes)}** ({total_bytes:,} bytes)  ",
        f"Total rows across CSVs: **{quality_summary['total_rows_across_csvs']:,}**  ",
        f"Byte-identical duplicate files detected: **{len(duplicate_pairs)}**",
        "",
        "## File Inventory",
        "",
        "| File Path | Type | Size | Rows | Cols | Missing % | Exact Dupes | Domain | Quality | Recommended Action |",
        "|---|---|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for r in records:
        lines.append(
            f"| `{r['file_path']}` | {r['file_type']} | {r['file_size_human']} | "
            f"{r.get('row_count') if r.get('row_count') is not None else 'N/A'} | "
            f"{r.get('column_count') if r.get('column_count') is not None else 'N/A'} | "
            f"{r.get('missing_pct') if r.get('missing_pct') is not None else 'N/A'} | "
            f"{r.get('exact_duplicate_rows') if r.get('exact_duplicate_rows') is not None else 'N/A'} | "
            f"{r['scientific_domain']} | {r.get('data_quality', 'unknown')} | {r['recommended_action']} |"
        )

    lines.extend(["", "## Byte-Identical Duplicates", ""])
    if duplicate_pairs:
        for dp in duplicate_pairs:
            lines.append(f"- `{dp['file']}` is byte-identical to `{dp['duplicate_of']}` (SHA-256: `{dp['sha256'][:16]}...`)")
    else:
        lines.append("- None detected.")

    lines.extend(["", "## Existing Application Consumers vs. Unused Datasets", ""])
    lines.append("### Actively Consumed Prior to ETL")
    for p in quality_summary["consumer_coverage"]["files_actively_used_by_app"]:
        lines.append(f"- `{p}`: {', '.join(KNOWN_CONSUMERS[p])}")
    lines.append("")
    lines.append("### Newly Added / Unused Prior to ETL")
    for p in quality_summary["consumer_coverage"]["files_unused_before_etl"]:
        lines.append(f"- `{p}`")

    lines.extend(["", "## Key Findings: Available vs. Missing vs. On-Demand", "",
        "- **Available Locally**: `PSCompPars` (composite exoplanets), `STELLARHOSTS` (host stars), Kepler `cumulative` KOI, `fpwg`, `koiapp`, `kep_conf_names`, `q1_q17_dr25_tce`, TESS `TOI`, `k2pandc`, `k2_conf_names`, `KELTP`, `XO`, `ML` (microlensing), `directimaging`, `table.csv` / `table_observations_summary.csv` (atmospheric spectroscopy), PHL `hwc.csv` (+ binary `hwc.sav`), and legacy `data/reference/*.csv`.",
        "- **Missing Locally (Lightweight Reference — Added via ETL)**: Structured Solar System physical/orbital/atmosphere/composition/moon reference dataset (`data/raw/solar_system/`), molecular reference metadata table (without downloading entire HITRAN/ExoMol line lists), and canonical image asset metadata registry (`assets/metadata/`).",
        "- **Intentionally Accessed On-Demand / API (NOT Bulk Downloaded)**: Kepler/TESS FITS light curves (MAST), full ESA Gaia DR3 catalog, full HITRAN/ExoMol line lists, raw direct-imaging FITS files, and time-dependent JPL Horizons ephemerides.",
        "- **Security Note**: `data/Habitable/hwc.sav` is a binary SPSS/IDL file and was **not** deserialized. Use the plain-text sibling `data/Habitable/hwc.csv`.",
    ])

    DOC_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return inventory_payload


if __name__ == "__main__":
    inv = run_audit()
    print(f"Audited {inv['total_files']} files ({inv['total_size_human']})")
    print(f"Byte duplicates: {len(inv['byte_duplicate_files'])}")
    for dp in inv["byte_duplicate_files"]:
        print(f"  DUP: {dp['file']} == {dp['duplicate_of']}")
