# 01 — Existing Database Audit

Audit executed read-only on `2026-12-20` against `cosmos.db` (`reports/database/database_inventory.json`, `reports/database/table_statistics.json`, `reports/database/query_baseline.json`).

## Baseline Summary
- **Engine**: SQLite `3.42.0` (`cosmos.db` local dev; PostgreSQL via `DATABASE_URL` in production)
- **File size (before)**: `60.05 MB`
- **Alembic revision (before)**: `784e82c0aab5` (drifted behind the 9 additive tables already created via `create_all`)
- **Tables (before)**: `23` | **Views (before)**: `0`
- **SQLite PRAGMAs (before)**: `foreign_keys = 0` (FK constraints NOT enforced!), `journal_mode = delete`, `integrity_check = ok`

## Findings by Severity

### High
1. **Foreign keys disabled on SQLite connections** (`app/db/database.py`): `PRAGMA foreign_keys=0` allowed **4 orphaned `model_runs` rows** to persist after `tests.py::test_upload_csv_light_curve` deleted parent `analysis_runs` rows (`15d6e4b2...`, `bcff97b2...`, `0c1b2785...`, `c55c58ba...` — all `cosmos-upload-baseline`).
2. **Alembic revision drift**: `alembic_version` remained at `784e82c0aab5` despite `9c2f4b1a8d7e` tables existing in `cosmos.db`.
3. **Full-table scans on hot query paths**:
   - `planets_by_host` (`WHERE host_star = 'TRAPPIST-1'`): `27.37 ms` (`SCAN planets`)
   - `planets_habitable_temp` (`WHERE equilibrium_temp_k BETWEEN 180 AND 320`): `9.41 ms` (`SCAN planets`)
   - `tess_top_esi` (`WHERE disposition = 'CP' ORDER BY esi_score DESC`): `3.92 ms` (`USE TEMP B-TREE FOR ORDER BY`)

### Medium
4. **No bounded connection pool configuration** (`app/db/database.py`): PostgreSQL engine lacked `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, and `DB_POOL_RECYCLE`.
5. **No SQL analytical views**: Aggregations required ad-hoc queries instead of reusable views (`v_catalog_completeness`, `v_data_freshness`, `v_exoplanet_catalog`, etc.).
6. **Missing reference & ML metadata tables**: No `detection_methods`, `molecules`, `dataset_versions`, `ml_datasets`, or `model_versions` tables in DB.

### Low / Informational
7. **`planets` row count = 6,505**: Includes 6,488 canonical `PSCompPars` rows plus 17 legacy rows retained safely from `transit_catalog.csv`.
8. **Journal mode `delete` on SQLite**: Upgraded to `WAL` (`journal_mode=wal`, `synchronous=NORMAL`, `busy_timeout=5000`) for safer concurrent reads.
9. **Zero duplicate natural keys**: 0 duplicate `planets.name`, 0 duplicate `stars.hostname`, 0 duplicate `tess_candidates.toi`.
