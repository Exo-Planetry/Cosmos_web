# 10 — Indexing, Views & Query Optimization

All timings below are **real measured median latencies** across 5 timed runs (after 1 warm-up) from `reports/database/query_baseline.json` vs. `reports/database/query_after.json` on `cosmos.db` (SQLite 3.42.0).

## Added Composite & Targeted Indexes

| Table | Index Name | Columns | Eliminated Bottleneck |
|---|---|---|---|
| `planets` | `ix_planets_host_star` | `(host_star)` | Full scan on host-star lookups |
| `planets` | `ix_planets_eqt_flux` | `(equilibrium_temp_k, stellar_flux)` | Full scan on habitable-zone temp/flux queries |
| `planets` | `ix_planets_radius_period` | `(radius_earth, orbital_period_days)` | Multi-feature range filters |
| `tess_candidates` | `ix_tess_disp_esi` | `(disposition, esi_score)` | Temp B-tree sort for top habitable TOIs |
| `object_aliases` | `ix_object_aliases_canon_sys` | `(canonical_name, id_system)` | Cross-catalog alias lookup |
| `atmospheric_spectra` | `ix_spectra_planet_type` | `(planet_name, spec_type)` | Planet + spectrum type filtering |
| `analysis_runs` | `ix_analysis_runs_user_created` | `(user_id, created_at)` | Authenticated user history pagination |

## Measured Before vs. After Performance

| Query | Before (ms) | After (ms) | Speedup | After Plan Summary |
|---|---:|---:|---:|---|
| `planets_by_host` | 27.3748 | 0.0582 | **470.36×** | `SEARCH planets USING INDEX ix_planets_host_star` |
| `planets_habitable_temp` | 9.4052 | 0.1134 | **82.94×** | `SEARCH planets USING INDEX ix_planets_eqt_flux` |
| `tess_top_esi` | 3.9237 | 0.1167 | **33.62×** | `SEARCH tess_candidates USING INDEX ix_tess_disp_esi` |
| `alias_lookup_kepler22` | 0.3575 | 0.0609 | **5.87×** | `MULTI-INDEX OR` |
| `solar_moons_jupiter` | 0.3092 | 0.0552 | **5.60×** | `SEARCH solar_system_bodies USING INDEX ix_solar_system_bodies_parent_body_id` |
| `planets_page_50` | 0.3706 | 0.1236 | **3.00×** | `SCAN planets USING INDEX ix_planets_name` |
| `stars_top_multiplanet` | 0.3494 | 0.1169 | **2.99×** | `SCAN stars USING INDEX ix_stars_sy_pnum` |
| `spectra_by_planet` | 0.4932 | 0.2301 | **2.14×** | `SCAN atmospheric_spectra` |
| `planets_search_kepler` | 0.5674 | 0.3327 | **1.71×** | `SCAN planets USING INDEX ix_planets_name` |
| `completeness_agg` | 33.1261 | 22.8633 | **1.45×** | `SCAN planets` (backed by `v_catalog_completeness`) |

## Analytical SQL Views (7)
- `v_exoplanet_catalog` (6,505 rows)
- `v_catalog_completeness` (1 row)
- `v_atmospheric_coverage` (3 rows)
- `v_molecular_evidence_summary` (5 rows)
- `v_solar_system_summary` (4 rows)
- `v_data_freshness` (17 rows)
- `v_tess_disposition_summary` (7 rows)

## Connection Pooling
Configured in `app/db/database.py` via `app/core/config.py`:
- PostgreSQL: `pool_pre_ping=True`, `DB_POOL_SIZE=5`, `DB_MAX_OVERFLOW=5`, `DB_POOL_TIMEOUT=30`, `DB_POOL_RECYCLE=1800`.
- SQLite: `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, `PRAGMA busy_timeout=5000`.
