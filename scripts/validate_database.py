"""Validate COSMOS database integrity, views, constraints, idempotency, and backup/restore."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import inspect, text

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import DATABASE_URL
from app.db.database import engine

REPORTS_DIR = ROOT / "reports" / "database"

REQUIRED_VIEWS = [
    "v_exoplanet_catalog",
    "v_catalog_completeness",
    "v_atmospheric_coverage",
    "v_molecular_evidence_summary",
    "v_solar_system_summary",
    "v_data_freshness",
    "v_tess_disposition_summary",
]

REQUIRED_INDEXES = {
    "planets": ["ix_planets_host_star", "ix_planets_eqt_flux", "ix_planets_radius_period"],
    "analysis_runs": ["ix_analysis_runs_user_created"],
    "tess_candidates": ["ix_tess_disp_esi"],
    "object_aliases": ["ix_object_aliases_canon_sys"],
    "atmospheric_spectra": ["ix_spectra_planet_type"],
}


def validate_all() -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    views = set(insp.get_view_names())
    checks: dict[str, Any] = {}
    passed_all = True

    with engine.connect() as conn:
        # 1. Views check
        missing_views = [v for v in REQUIRED_VIEWS if v not in views]
        view_rows = {}
        for v in REQUIRED_VIEWS:
            if v in views:
                cnt = int(conn.execute(text(f'SELECT COUNT(*) FROM "{v}"')).scalar() or 0)
                view_rows[v] = cnt
        checks["views"] = {"passed": len(missing_views) == 0, "missing": missing_views, "row_counts": view_rows}
        passed_all &= checks["views"]["passed"]

        # 2. Composite indexes check
        missing_indexes = []
        for tbl, ix_list in REQUIRED_INDEXES.items():
            present = {ix["name"] for ix in insp.get_indexes(tbl)} if tbl in tables else set()
            for ix in ix_list:
                if ix not in present:
                    missing_indexes.append(f"{tbl}.{ix}")
        checks["indexes"] = {"passed": len(missing_indexes) == 0, "missing": missing_indexes}
        passed_all &= checks["indexes"]["passed"]

        # 3. PRAGMAs & integrity (SQLite)
        if DATABASE_URL.startswith("sqlite"):
            fk_on = int(conn.execute(text("PRAGMA foreign_keys")).scalar() or 0)
            j_mode = str(conn.execute(text("PRAGMA journal_mode")).scalar())
            integrity = str(conn.execute(text("PRAGMA integrity_check")).scalar())
            fk_violations = len(conn.execute(text("PRAGMA foreign_key_check")).fetchall())
            checks["sqlite_health"] = {
                "passed": fk_on == 1 and integrity == "ok" and fk_violations == 0,
                "foreign_keys_pragma": fk_on,
                "journal_mode": j_mode,
                "integrity_check": integrity,
                "foreign_key_violations": fk_violations,
            }
            passed_all &= checks["sqlite_health"]["passed"]

        # 4. Duplicate uniqueness checks on primary natural keys
        dup_planets = int(conn.execute(text("SELECT COUNT(*) - COUNT(DISTINCT name) FROM planets")).scalar() or 0)
        dup_stars = int(conn.execute(text("SELECT COUNT(*) - COUNT(DISTINCT hostname) FROM stars")).scalar() or 0)
        dup_toi = int(conn.execute(text("SELECT COUNT(*) - COUNT(DISTINCT toi) FROM tess_candidates")).scalar() or 0)
        checks["uniqueness"] = {
            "passed": dup_planets == 0 and dup_stars == 0 and dup_toi == 0,
            "duplicate_planets": dup_planets,
            "duplicate_stars": dup_stars,
            "duplicate_toi": dup_toi,
        }
        passed_all &= checks["uniqueness"]["passed"]

        # 5. Reference vocabulary counts
        ref_counts = {
            "detection_methods": int(conn.execute(text("SELECT COUNT(*) FROM detection_methods")).scalar() or 0),
            "molecules": int(conn.execute(text("SELECT COUNT(*) FROM molecules")).scalar() or 0),
            "dataset_versions": int(conn.execute(text("SELECT COUNT(*) FROM dataset_versions")).scalar() or 0),
            "ml_datasets": int(conn.execute(text("SELECT COUNT(*) FROM ml_datasets")).scalar() or 0),
            "model_versions": int(conn.execute(text("SELECT COUNT(*) FROM model_versions")).scalar() or 0),
            "solar_system_bodies": int(conn.execute(text("SELECT COUNT(*) FROM solar_system_bodies")).scalar() or 0),
        }
        checks["reference_seeds"] = {
            "passed": all(v > 0 for v in ref_counts.values()),
            "counts": ref_counts,
        }
        passed_all &= checks["reference_seeds"]["passed"]

        # 6. Scientific sanity: Venus retrograde sidereal vs positive solar day; Earth present
        venus = conn.execute(
            text("SELECT sidereal_rotation_hours, solar_day_hours FROM solar_system_bodies WHERE name='Venus'")
        ).fetchone()
        checks["scientific_sanity"] = {
            "passed": venus is not None and venus[0] < 0 and venus[1] > 0,
            "venus_sidereal_rotation_hours": venus[0] if venus else None,
            "venus_solar_day_hours": venus[1] if venus else None,
        }
        passed_all &= checks["scientific_sanity"]["passed"]

    # 7. Online backup & restore test (SQLite)
    if DATABASE_URL.startswith("sqlite"):
        src_db = ROOT / "cosmos.db"
        with tempfile.TemporaryDirectory() as tmpdir:
            backup_path = Path(tmpdir) / "cosmos_backup_test.db"
            s_conn = sqlite3.connect(str(src_db))
            b_conn = sqlite3.connect(str(backup_path))
            try:
                s_conn.backup(b_conn)
            finally:
                s_conn.close()
            check_res = b_conn.execute("PRAGMA integrity_check").fetchone()[0]
            b_planets = b_conn.execute("SELECT COUNT(*) FROM planets").fetchone()[0]
            b_alembic = b_conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            b_conn.close()
            backup_size = backup_path.stat().st_size
        checks["backup_restore_test"] = {
            "passed": check_res == "ok" and b_planets >= 6488,
            "integrity_check": check_res,
            "restored_planets_count": int(b_planets),
            "restored_alembic_version": str(b_alembic),
            "backup_bytes": int(backup_size),
        }
        passed_all &= checks["backup_restore_test"]["passed"]

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "all_passed": passed_all,
        "checks": checks,
    }
    (REPORTS_DIR / "data_quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = validate_all()
    print(json.dumps(rep, indent=2))
    raise SystemExit(0 if rep["all_passed"] else 1)
