# 01 — Existing Project Architecture Audit

Generated from direct inspection of `d:\My Projects\HPX\Cosmos_web` on `2026-12-20`.

## 1. Actual Repository Structure

```text
Cosmos_web/
├── alembic/                 # Alembic migration config (1 initial revision)
├── app/
│   ├── api/                 # routes.py (910 LOC), archive_routes.py, space_routes.py
│   ├── core/                # config.py, cache.py, limits.py, security.py
│   ├── db/                  # database.py, models.py, repository.py, seed.py
│   ├── ml/                  # anomaly.py, model_registry.py, advanced.py, uncertainty.py, active_learning.py, explainability.py, shap_service.py
│   ├── schemas/             # api.py (Pydantic schemas)
│   ├── science/             # analysis.py, habitability.py, transit.py, transit_sim.py, orbit.py, atmosphere.py, imaging.py, lensing.py, physics.py
│   ├── services/            # nasa.py, exoplanet_archive.py, space_apis.py, report.py
│   └── main.py              # FastAPI app, lifespan seeding, SPA static serving
├── data/
│   ├── Habitable/           # hwc.csv (5,599 rows), hwc.sav (binary)
│   ├── Kepler/              # cumulative, fpwg, kep_conf_names, koiapp, q1_q17_dr25_tce
│   ├── Planetary Systems/   # PSCompPars, STELLARHOSTS, transit.csv, ML, directimaging, table.csv, table_observations_summary.csv, 2x PS
│   ├── Transit Surveys/     # TOI, k2pandc, k2_conf_names, KELTP, PS, XO
│   └── reference/           # Legacy transit_catalog.csv, direct_imaging_catalog.csv, microlensing_catalog.csv
├── docs/                    # API.md, DATABASE.md
├── frontend/                # React 18 + TypeScript + Vite + Tailwind + TanStack Query + Recharts
├── models/                  # registry.json (4 research, 1 baseline — empty metrics)
├── cosmos.db                # Local SQLite database (~6.07 MB; 4,169 planets, 0 tess_candidates)
├── tests.py                 # 16 pytest tests (all passing at baseline)
├── requirements.txt         # Core web dependencies
├── requirements-ml.txt      # Optional heavy ML dependencies
├── render.yaml / Procfile / vercel.json
└── datapipeline.md          # Master implementation specification
```

## 2. Verified Technology Stack

| Layer | Specification | Verified in Repo |
|---|---|---|
| Backend | FastAPI, Uvicorn | `requirements.txt`, `app/main.py` |
| Validation | Pydantic v2 | `app/schemas/api.py`, `app/api/space_routes.py` |
| ORM / DB | SQLAlchemy 2.x, SQLite (local) / PostgreSQL (prod via `DATABASE_URL`) | `app/db/database.py`, `app/core/config.py` |
| Migrations | Alembic (`784e82c0aab5`) | `alembic/versions/` |
| HTTP Client | `httpx` | `app/services/nasa.py`, `app/services/space_apis.py` |
| Scientific | `numpy`, `pandas`, `scipy`, `scikit-learn` (installed); `astropy`, `reportlab`, `shap` (in manifests, NOT installed in active Python 3.11 env) | Verified via `importlib` |
| Deep Learning | `torch` 2.14.0, `xgboost` 3.2.0 (installed) | `app/ml/advanced.py` |
| Frontend | React 18, TypeScript, Vite 5, Tailwind CSS 4, TanStack Query 5, Recharts 3, React Router 7 | `frontend/package.json` |
| Testing | `pytest` 9.1.1 (16/16 passing baseline) | `tests.py` |

## 3. Existing Architecture Diagram

```mermaid
flowchart LR
    UI["React + Vite Frontend\n(frontend/src/)"] --> API["FastAPI App\n(app/main.py)"]
    API --> R1["app/api/routes.py"]
    API --> R2["app/api/archive_routes.py"]
    API --> R3["app/api/space_routes.py"]
    R1 --> SCI["app/science/*"]
    R1 --> ML["app/ml/anomaly.py\n(2-feature IsolationForest)"]
    R1 --> DB[("SQLite cosmos.db /\nPostgreSQL")]
    R2 --> NEA["exoplanet_archive.py\n(NASA TAP + reference CSVs)"]
    R3 --> SP["space_apis.py\n(APOD, Images, CAD, Fireball,\nEONET, ISS, Horizons, SIMBAD)"]
    NEA --> DB
    SP --> DB
    SEED["app/db/seed.py\n(max 500 rows from legacy transit_catalog.csv)"] --> DB
```

## 4. Existing Data Flow

1. On startup (`app/main.py:22-28`), `seed_reference()` reads `data/reference/transit_catalog.csv` and inserts up to 500 missing planets into `planets`.
2. `app/api/archive_routes.py` serves live NASA TAP queries (with `ExternalCache` DB caching) and local `direct_imaging_catalog.csv` / `microlensing_catalog.csv`.
3. `app/api/space_routes.py` serves NASA/JPL/SIMBAD/Open Notify APIs and local `tess_candidates` (currently **0 rows**).
4. `app/api/routes.py` serves unified analysis, CRUD, reports, and active-learning endpoints.

## 5. Findings (Classified by Severity)

### Critical
1. **Unauthenticated sync mutation endpoints** (`app/api/space_routes.py:55-61`, `86-92`): `POST /api/space/catalog/sync` and `POST /api/space/tess/sync` lack `require_role` authentication, allowing any anonymous client to trigger upstream NASA TAP writes and database mutations.

### High
2. **Rich local datasets completely unused** (`data/Habitable/`, `data/Kepler/`, `data/Planetary Systems/`, `data/Transit Surveys/`): 22 newly added scientific CSV/SAV files (~69 MB) including `PSCompPars` (6,488 confirmed planets), `STELLARHOSTS` (5,350 unique hosts), `hwc.csv` (5,599 rows), `cumulative` KOI (9,564 rows), `TOI` (8,183 rows), and JWST atmospheric metadata (`table.csv`, `table_observations_summary.csv`) are not ingested or exposed.
3. **Hardcoded approximate fallback statistics** (`app/services/exoplanet_archive.py:66-92`): `_local_stats_fallback()` returns fabricated discovery method/year counts (`Transit: 4300`, `2025: 250`) instead of computing exact counts from the local database/catalog.
4. **Legacy `transitspec` TAP query** (`app/services/exoplanet_archive.py:345-358`): Uses legacy `transitspec` table instead of supporting the new local atmospheric spectroscopy summary (`table.csv`, `table_observations_summary.csv`) and updated NASA atmospheric service.
5. **Scientific unit trap across catalogs**: `pscomppars`/`ps` store `pl_trandep` in **percent (%)**, whereas `TOI` and Kepler `cumulative` (`koi_depth`) store transit depth in **ppm**. Similarly, Kepler uses **BKJD** (`koi_time0bk`) while TESS TOI uses **BJD** (`pl_tranmid`). No canonical normalization layer existed prior to ETL.
6. **Minimum mass (`Msini`) conflation risk** (`app/db/repository.py`): `pl_bmasse` contains true mass, `Msini`, or `M*sin(i)/sin(i)` depending on `pl_bmassprov`; provenance was not surfaced as a first-class normalized field.
7. **HTTP (non-HTTPS) external call** (`app/services/space_apis.py:490`): Open Notify ISS API uses `http://api.open-notify.org/iss-now.json`.
8. **Missing `.gitignore` rules for large data/cache/artifacts** (`.gitignore:1-11`): Raw datasets, staging files, caches, and generated parquet/model artifacts are not ignored, risking accidental large commits.

### Medium
9. **Empty `tess_candidates` table**: `cosmos.db` has 0 rows in `tess_candidates` despite `data/Transit Surveys/TOI_2026.12.20_00.18.35.csv` having 8,183 local TOIs.
10. **Outdated / incomplete `planets` table**: `cosmos.db` has 4,169 planets sourced from legacy `transit_catalog.csv` rather than the canonical 6,488-planet `PSCompPars` composite catalog.
11. **Missing scientific tables / provenance models** (`app/db/models.py`): No tables for `data_sources`, `dataset_versions`, `ingestion_runs`, `data_quality_results`, `stars`, `object_aliases`, `atmospheric_spectra`, `molecular_evidence`, `solar_system_bodies`, `body_composition`, or `image_assets`.
12. **2-feature in-memory anomaly detector** (`app/ml/anomaly.py:24-56`): Fits `IsolationForest` on only `(pl_rade, pl_orbper)` dynamically at request time without versioning, persisted artifact, or multi-feature evaluation.
13. **Empty model registry metrics & non-standard schema** (`models/registry.json`): Lacks dataset version, feature schema version, checksum, seed, limitations, and validated baseline models.
14. **Missing optional dependencies in active Python environment**: `astropy`, `pyarrow`, `reportlab`, `shap`, `duckdb`, `lightkurve`, `astroquery` are not installed in Python 3.11.4, causing `app/science/transit.py` BLS and FITS parsing to fall back gracefully or raise `ImportError`.
15. **No structured Solar System bodies/moons/composition dataset or image asset registry**: `app/api/routes.py:727-755` hardcodes only 8 planets with 4 fields each (no Sun, dwarf planets, moons, atmospheres, compositions, solar vs. sidereal rotation periods, or image metadata).

### Low
16. **Duplicate / near-duplicate files**: `data/Planetary Systems/PS_2026.12.19_23.34.41.csv` and `PS_2026.12.19_23.35.29.csv` are both 26×92 (30,460 bytes). `STELLARHOSTS` contains 6,730 exact duplicate rows; `data/reference/transit_catalog.csv` contains 5,384 exact duplicate rows.
17. **Binary `hwc.sav` present alongside `hwc.csv`** (`data/Habitable/hwc.sav`): Redundant binary archive that should not be deserialized by automated pipelines.
18. **In-memory cache (`app/core/cache.py`) lacks freshness metadata** (`fresh`, `cached`, `stale`, `unavailable`).

### Informational
19. **Baseline test suite is healthy**: 16/16 pytest tests pass in 21.47s.
20. **Frontend already has modern pagination/query stack**: `@tanstack/react-query` v5, `recharts` v3, `react-router-dom` v7, and `apiFetch` helper (`frontend/src/lib/api.ts`) are already present.
21. **PyTorch research models are honestly marked**: `app/ml/advanced.py` correctly states models are untrained research architectures.

## 6. Backward Compatibility Risks & Mitigation

- Existing tables (`users`, `planets`, `observations`, `analysis_runs`, `model_runs`, `saved_targets`, `activity_logs`, `alerts`, `comments`, `workspaces`, `active_learning_queue`, `external_cache`, `tess_candidates`) MUST remain intact and unmodified destructively.
- All new tables are additive (`Base.metadata.create_all` + Alembic migration revision).
- Existing API endpoints (`/api/planets`, `/api/archive/*`, `/api/space/*`, `/api/solar-system/*`, `/api/analysis*`) retain their exact response shapes while gaining optional metadata fields (`freshness`, `data_status`, `source`).
- `POST /api/space/catalog/sync` and `POST /api/space/tess/sync` will require authentication (`researcher` or `admin` role) as required by Section 43/45 of `datapipeline.md`.

## 7. Implementation Priorities

1. **P0 (Data Engineering Core)**: Source registry, safe HTTP extractor with validation/backoff/checksums, scientific cleaning, unit normalization, entity resolution, deduplication, physics feature engineering, additive DB schema, idempotent ETL loading of local verified datasets (6,488 planets, 5,350 hosts, 8,183 TOIs, 5,599 HWC links, 1,898 spectra metadata, 764 JWST obs summaries, Solar System bodies/moons/composition, image asset metadata).
2. **P1 (Analytics & ML)**: Reproducible EDA reports (`reports/eda/`, `reports/data_quality/`), leakage-aware group-split ML datasets (`data/training/`), baseline Kepler KOI classifiers (Logistic Regression, Random Forest, Gradient Boosting), HWC habitability proxy baselines, multi-feature IsolationForest anomaly detector, scientific validation, updated `models/registry.json`.
3. **P2 (Backend, Security & Frontend)**: Replace hardcoded fallback stats with real DB aggregations, expose `/api/v1/data/*` monitoring/governance endpoints, expose enriched Solar System/spectra/molecular evidence/image metadata APIs, protect sync routes with RBAC, add freshness metadata to frontend API calls, and update `.gitignore`.
4. **P3 (Verification & Docs)**: Comprehensive unit/scientific/ML/integration test suite, storage measurements, and complete `docs/data_engineering/01..16` documentation set.
