"""Read-only database audit & query baseline profiler for COSMOS / HEES.

Outputs:
  - reports/database/database_inventory.json
  - reports/database/table_statistics.json
  - reports/database/query_baseline.json

Usage:
  python scripts/audit_database.py
  python scripts/audit_database.py --label after
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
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


def _measure_queries(conn) -> dict[str, Any]:
    """Run safe, read-only representative queries and record median execution time (ms)."""
    benchmarks: dict[str, str] = {
        "planets_page_50": "SELECT id, name, host_star, radius_earth, mass_earth, orbital_period_days FROM planets ORDER BY name LIMIT 50 OFFSET 0",
        "planets_search_kepler": "SELECT id, name, host_star FROM planets WHERE name LIKE '%Kepler%' ORDER BY name LIMIT 50",
        "planets_habitable_temp": "SELECT id, name, equilibrium_temp_k, stellar_flux FROM planets WHERE equilibrium_temp_k BETWEEN 180 AND 320 LIMIT 50",
        "planets_by_host": "SELECT id, name, host_star FROM planets WHERE host_star = 'TRAPPIST-1'",
        "stars_top_multiplanet": "SELECT hostname, sy_pnum, st_teff_k FROM stars ORDER BY sy_pnum DESC LIMIT 50",
        "alias_lookup_kepler22": "SELECT canonical_name, id_system, external_id FROM object_aliases WHERE external_id = 'Kepler-22 b' OR canonical_name = 'Kepler-22 b'",
        "tess_top_esi": "SELECT toi, disposition, radius_earth, esi_score FROM tess_candidates WHERE disposition = 'CP' ORDER BY esi_score DESC LIMIT 50",
        "spectra_by_planet": "SELECT planet_name, spec_type, instrument FROM atmospheric_spectra WHERE planet_name LIKE '%WASP-39%'",
        "solar_moons_jupiter": "SELECT name, mean_radius_km, surface_gravity_m_s2 FROM solar_system_bodies WHERE parent_body_id = '599'",
        "completeness_agg": "SELECT COUNT(*), COUNT(mass_earth), COUNT(radius_earth), COUNT(equilibrium_temp_k), COUNT(stellar_flux) FROM planets",
    }

    results: dict[str, Any] = {}
    is_sqlite = DATABASE_URL.startswith("sqlite")
    for name, sql in benchmarks.items():
        # Warm-up + 5 timed runs
        timings_ms: list[float] = []
        row_count = 0
        try:
            for i in range(6):
                t0 = time.perf_counter()
                rows = conn.execute(text(sql)).fetchall()
                dt = (time.perf_counter() - t0) * 1000.0
                if i > 0:
                    timings_ms.append(dt)
                row_count = len(rows)
            plan = []
            if is_sqlite:
                plan = [str(r) for r in conn.execute(text(f"EXPLAIN QUERY PLAN {sql}")).fetchall()]
            timings_ms.sort()
            results[name] = {
                "rows_returned": row_count,
                "median_ms": round(timings_ms[len(timings_ms) // 2], 4),
                "min_ms": round(timings_ms[0], 4),
                "max_ms": round(timings_ms[-1], 4),
                "query_plan": plan,
            }
        except Exception as exc:
            results[name] = {"error": str(exc)}
    return results


def run_audit(label: str = "baseline") -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    insp = inspect(engine)
    dialect = engine.dialect.name
    tables = sorted(insp.get_table_names())
    views = sorted(insp.get_view_names())

    db_file_size = None
    db_version = None
    if dialect == "sqlite":
        db_path = ROOT / "cosmos.db"
        if db_path.exists():
            db_file_size = db_path.stat().st_size

    table_details: dict[str, Any] = {}
    table_stats: dict[str, Any] = {}

    with engine.connect() as conn:
        if dialect == "sqlite":
            db_version = conn.execute(text("SELECT sqlite_version()")).scalar()
            fk_pragma = conn.execute(text("PRAGMA foreign_keys")).scalar()
            journal_mode = conn.execute(text("PRAGMA journal_mode")).scalar()
            integrity = conn.execute(text("PRAGMA integrity_check")).scalar()
        else:
            db_version = str(conn.execute(text("SELECT version()")).scalar())
            fk_pragma = True
            journal_mode = "mvcc"
            integrity = "n/a"

        alembic_rev = None
        if "alembic_version" in tables:
            alembic_rev = conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()

        for tbl in tables:
            cols = [
                {
                    "name": c["name"],
                    "type": str(c["type"]),
                    "nullable": bool(c.get("nullable", True)),
                    "default": str(c.get("default")) if c.get("default") is not None else None,
                }
                for c in insp.get_columns(tbl)
            ]
            pk = insp.get_pk_constraint(tbl)
            fks = insp.get_foreign_keys(tbl)
            uqs = insp.get_unique_constraints(tbl)
            idxs = insp.get_indexes(tbl)
            row_count = int(conn.execute(text(f'SELECT COUNT(*) FROM "{tbl}"')).scalar() or 0)

            table_details[tbl] = {
                "row_count": row_count,
                "columns": cols,
                "primary_key": pk.get("constrained_columns", []),
                "foreign_keys": [
                    {
                        "columns": fk.get("constrained_columns", []),
                        "referred_table": fk.get("referred_table"),
                        "referred_columns": fk.get("referred_columns", []),
                    }
                    for fk in fks
                ],
                "unique_constraints": [u.get("column_names", []) for u in uqs],
                "indexes": [
                    {"name": ix["name"], "columns": ix["column_names"], "unique": bool(ix.get("unique"))}
                    for ix in idxs
                ],
            }
            table_stats[tbl] = {
                "row_count": row_count,
                "column_count": len(cols),
                "index_count": len(idxs),
                "fk_count": len(fks),
            }

        # Check key nullability / completeness on planets & stars
        if "planets" in tables:
            p_row = conn.execute(
                text(
                    "SELECT COUNT(*), COUNT(host_star), COUNT(radius_earth), COUNT(mass_earth), "
                    "COUNT(orbital_period_days), COUNT(equilibrium_temp_k), COUNT(stellar_flux) FROM planets"
                )
            ).fetchone()
            table_stats["planets"]["completeness"] = {
                "total": int(p_row[0]),
                "host_star": int(p_row[1]),
                "radius_earth": int(p_row[2]),
                "mass_earth": int(p_row[3]),
                "orbital_period_days": int(p_row[4]),
                "equilibrium_temp_k": int(p_row[5]),
                "stellar_flux": int(p_row[6]),
            }

        # Orphan check: saved_targets.planet_id -> planets.id
        orphans: dict[str, int] = {}
        if "saved_targets" in tables and "planets" in tables:
            orphans["saved_targets_missing_planet"] = int(
                conn.execute(
                    text("SELECT COUNT(*) FROM saved_targets WHERE planet_id IS NOT NULL AND planet_id NOT IN (SELECT id FROM planets)")
                ).scalar() or 0
            )
        if "observations" in tables and "planets" in tables:
            orphans["observations_missing_planet"] = int(
                conn.execute(
                    text("SELECT COUNT(*) FROM observations WHERE planet_id IS NOT NULL AND planet_id NOT IN (SELECT id FROM planets)")
                ).scalar() or 0
            )

        query_results = _measure_queries(conn)

    inventory = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "label": label,
        "dialect": dialect,
        "engine_version": db_version,
        "alembic_revision": alembic_rev,
        "database_file_bytes": db_file_size,
        "database_file_mb": round(db_file_size / (1024 * 1024), 2) if db_file_size is not None else None,
        "sqlite_foreign_keys_pragma": fk_pragma,
        "journal_mode": journal_mode,
        "integrity_check": integrity,
        "table_count": len(tables),
        "view_count": len(views),
        "views": views,
        "orphan_checks": orphans,
        "tables": table_details,
    }

    (REPORTS_DIR / "database_inventory.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    (REPORTS_DIR / "table_statistics.json").write_text(json.dumps(table_stats, indent=2), encoding="utf-8")
    qfile = REPORTS_DIR / ("query_baseline.json" if label == "baseline" else f"query_{label}.json")
    qfile.write_text(json.dumps({"generated_at_utc": inventory["generated_at_utc"], "label": label, "queries": query_results}, indent=2), encoding="utf-8")
    return inventory


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="baseline")
    args = parser.parse_args()
    inv = run_audit(label=args.label)
    print(f"Database audit ({args.label}): dialect={inv['dialect']} v{inv['engine_version']} alembic={inv['alembic_revision']} size={inv['database_file_mb']} MB tables={inv['table_count']} views={inv['view_count']} integrity={inv['integrity_check']} fk_pragma={inv['sqlite_foreign_keys_pragma']} journal={inv['journal_mode']}")
    for t, st in inv["tables"].items():
        print(f"  {t:25s}: rows={st['row_count']:6d} cols={len(st['columns']):2d} idxs={len(st['indexes']):2d} fks={len(st['foreign_keys']):2d}")
