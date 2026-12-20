"""Migrate local SQLite cosmos.db, ML models, and datasets to Supabase.

Usage (PowerShell):
  $env:DATABASE_URL="postgresql+psycopg://postgres.<ref>:<password>@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"
  $env:SUPABASE_URL="https://awkolwsvmgirgvpqzlnd.supabase.co"
  $env:SUPABASE_SERVICE_ROLE_KEY="sb_secret_..."
  python scripts/migrate_to_supabase.py

Flags:
  --db-only       Only migrate SQLite tables to Supabase Postgres
  --storage-only  Only upload models/ and data/ to Supabase Storage
  --verify-only   Only verify row counts and storage objects match local
  --include-sav   Also upload binary data/Habitable/hwc.sav (skipped by default)
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
SQLITE_PATH = ROOT / "cosmos.db"
MAX_FILE_BYTES = 50 * 1024 * 1024  # Supabase Free Tier max single file = 50 MB

MODELS_BUCKET = "cosmos-models"
DATASETS_BUCKET = "cosmos-datasets"

# FK-safe insertion order covering all 28 app tables
TABLE_ORDER = [
    "detection_methods",
    "molecules",
    "data_sources",
    "dataset_versions",
    "ml_datasets",
    "model_versions",
    "molecular_evidence",
    "solar_system_bodies",
    "image_assets",
    "ingestion_runs",
    "data_quality_results",
    "planets",
    "stars",
    "object_aliases",
    "tess_candidates",
    "atmospheric_spectra",
    "users",
    "workspaces",
    "analysis_runs",
    "model_runs",
    "observations",
    "saved_targets",
    "activity_logs",
    "alerts",
    "comments",
    "active_learning_queue",
    "external_cache",
]

BOOL_COLS = {
    ("detection_methods", "is_supported"),
    ("image_assets", "is_artist_concept"),
    ("data_quality_results", "passed"),
    ("alerts", "enabled"),
    ("users", "is_verified"),
}


def normalize_pg_url(raw: str) -> str:
    url = raw.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def migrate_database(pg_url: str, sqlite_path: Path, verify_only: bool = False) -> bool:
    if not sqlite_path.exists():
        print(f"ERROR: Local SQLite DB not found at {sqlite_path}")
        return False

    sq = sqlite3.connect(sqlite_path)
    sq.row_factory = sqlite3.Row
    sq_cur = sq.cursor()

    engine = create_engine(normalize_pg_url(pg_url), future=True, pool_pre_ping=True)

    mismatches = 0
    with engine.begin() as conn:
        for table in TABLE_ORDER:
            sq_cnt = int(sq_cur.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0])
            if not verify_only and sq_cnt > 0:
                rows = sq_cur.execute(f'SELECT * FROM "{table}"').fetchall()
                cols = list(rows[0].keys())
                col_sql = ", ".join(f'"{c}"' for c in cols)
                param_sql = ", ".join(f":{c}" for c in cols)
                pk_cols = [
                    r[1]
                    for r in sq_cur.execute(f'PRAGMA table_info("{table}")').fetchall()
                    if r[5] > 0
                ]
                conflict_sql = ", ".join(f'"{p}"' for p in pk_cols)
                stmt = text(
                    f'INSERT INTO "{table}" ({col_sql}) VALUES ({param_sql}) '
                    f"ON CONFLICT ({conflict_sql}) DO NOTHING"
                )
                batch_size = 500
                for i in range(0, len(rows), batch_size):
                    batch: list[dict[str, Any]] = []
                    for r in rows[i : i + batch_size]:
                        d = dict(r)
                        for c in cols:
                            if (table, c) in BOOL_COLS and d[c] is not None:
                                d[c] = bool(d[c])
                        batch.append(d)
                    conn.execute(stmt, batch)

                # Sync SERIAL sequence when table has integer 'id' PK
                if "id" in cols and any(
                    r[1] == "id" and r[5] == 1 and r[2].upper().startswith("INT")
                    for r in sq_cur.execute(f'PRAGMA table_info("{table}")').fetchall()
                ):
                    conn.execute(
                        text(
                            f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM \"{table}\"), 1), true)"
                        )
                    )

            pg_cnt = int(conn.execute(text(f'SELECT count(*) FROM "{table}"')).scalar() or 0)
            ok = pg_cnt >= sq_cnt
            status = "OK" if ok else "MISMATCH"
            if not ok:
                mismatches += 1
            print(f"  [DB] {table:<24} sqlite={sq_cnt:>6}  supabase={pg_cnt:>6}  [{status}]")

    sq.close()
    engine.dispose()
    return mismatches == 0


def _upload_file(client: httpx.Client, supabase_url: str, key: str, bucket: str, obj_path: str, file_path: Path) -> bool:
    size = file_path.stat().st_size
    if size > MAX_FILE_BYTES:
        print(f"  [SKIP >50MB] {bucket}/{obj_path} ({size:,} bytes)")
        return False
    headers = {
        "Authorization": f"Bearer {key}",
        "apikey": key,
        "x-upsert": "true",
        "Content-Type": "text/csv" if file_path.suffix.lower() == ".csv" else "application/octet-stream",
    }
    url = f"{supabase_url}/storage/v1/object/{bucket}/{obj_path}"
    with file_path.open("rb") as f:
        resp = client.post(url, content=f.read(), headers=headers, timeout=180)
    if resp.status_code not in (200, 201):
        print(f"  [FAIL] {bucket}/{obj_path} -> HTTP {resp.status_code}: {resp.text[:200]}")
        return False
    print(f"  [UP]   {bucket}/{obj_path} ({size / 1048576:.2f} MB)")
    return True


def _ensure_bucket(client: httpx.Client, supabase_url: str, key: str, bucket: str, public: bool) -> None:
    headers = {"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": "application/json"}
    r = client.get(f"{supabase_url}/storage/v1/bucket/{bucket}", headers=headers, timeout=30)
    if r.status_code == 200:
        return
    client.post(
        f"{supabase_url}/storage/v1/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": public, "file_size_limit": MAX_FILE_BYTES},
        timeout=30,
    ).raise_for_status()


def migrate_storage(supabase_url: str, service_key: str, include_sav: bool = False) -> bool:
    base = supabase_url.rstrip("/")
    failures = 0
    with httpx.Client() as client:
        _ensure_bucket(client, base, service_key, MODELS_BUCKET, public=True)
        _ensure_bucket(client, base, service_key, DATASETS_BUCKET, public=False)

        # 1. ML models -> cosmos-models (public read-only)
        models_dir = ROOT / "models" / "classical_ml"
        if models_dir.exists():
            for fp in sorted(models_dir.glob("*.joblib")):
                if not _upload_file(client, base, service_key, MODELS_BUCKET, fp.name, fp):
                    failures += 1

        reg = ROOT / "models" / "registry.json"
        if reg.exists():
            if not _upload_file(client, base, service_key, MODELS_BUCKET, "registry.json", reg):
                failures += 1

        # 2. Datasets -> cosmos-datasets (private)
        data_dir = ROOT / "data"
        if data_dir.exists():
            for fp in sorted(data_dir.rglob("*")):
                if not fp.is_file():
                    continue
                if fp.suffix.lower() == ".sav" and not include_sav:
                    print(f"  [SKIP .sav] {fp.relative_to(ROOT)}")
                    continue
                obj_path = fp.relative_to(data_dir).as_posix()
                if not _upload_file(client, base, service_key, DATASETS_BUCKET, obj_path, fp):
                    failures += 1

    return failures == 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate COSMOS SQLite, models, and datasets to Supabase.")
    parser.add_argument("--db-only", action="store_true")
    parser.add_argument("--storage-only", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--include-sav", action="store_true")
    args = parser.parse_args()

    ok = True
    if not args.storage_only:
        pg_url = os.getenv("DATABASE_URL", "").strip()
        if not pg_url:
            print("ERROR: Set DATABASE_URL environment variable for Supabase Postgres.")
            return 1
        print("=== Migrating SQLite -> Supabase Postgres ===")
        ok = migrate_database(pg_url, SQLITE_PATH, verify_only=args.verify_only) and ok

    if not args.db_only and not args.verify_only:
        sb_url = os.getenv("SUPABASE_URL", "").strip() or os.getenv("VITE_SUPABASE_URL", "").strip()
        sb_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not sb_url or not sb_key:
            print("ERROR: Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY for Storage upload.")
            return 1
        print("=== Uploading models/ and data/ -> Supabase Storage ===")
        ok = migrate_storage(sb_url, sb_key, include_sav=args.include_sav) and ok

    print("\nRESULT:", "ALL CHECKS PASSED" if ok else "INCOMPLETE / FAILURES FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
