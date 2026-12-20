# 14 — Migrations, Backup & Recovery

## Alembic Migration History
| Revision | Description |
|---|---|
| `784e82c0aab5` | Initial COSMOS schema |
| `9c2f4b1a8d7e` | Additive data engineering, stars, aliases, spectra, molecular evidence, solar system, and image assets tables |
| `a7d3e9f2c1b4` | Reference tables (`detection_methods`, `molecules`, `dataset_versions`, `ml_datasets`, `model_versions`), 7 targeted composite indexes, and 7 analytical SQL views **(HEAD)** |

Commands:
```bash
alembic current
alembic upgrade head
```

## Backup & Recovery Procedures

### Local SQLite (Verified)
Tested via `scripts/validate_database.py` using Python's online `sqlite3.Connection.backup()` API into an isolated temp directory:
- `integrity_check`: **`ok`**
- Restored `planets`: **`6,505`**
- Restored `alembic_version`: **`a7d3e9f2c1b4`**
- Backup size: **`64,876,544` bytes (~61.87 MB)**

### Production PostgreSQL
Use a libpq-compatible connection URI (not `postgresql+psycopg://`):
```bash
pg_dump --format=custom --file=hees_backup.dump "$PG_CONNECTION_URI"
pg_restore --clean --if-exists --dbname="$PG_TEST_URI" hees_backup.dump
```
Back up external files (`data/raw/`, `data/training/`, `models/classical_ml/`, `assets/`) separately since logical DB dumps do not contain out-of-database files.
