# 04 — Target Hybrid Data Architecture

## Architecture Overview

COSMOS / HEES uses a hybrid architecture combining verified local catalogs, normalized relational storage (SQLite locally / PostgreSQL in production), bounded on-demand APIs, versioned ML splits, and lightweight analytics outputs.

```mermaid
flowchart TB
    subgraph Sources["Official Data Sources"]
        L["Local Verified Snapshots\n(data/ — 25 files, 107.67 MB)"]
        TAP["NASA Exoplanet Archive TAP\n(pscomppars, stellarhosts, cumulative, toi)"]
        API["Live Public APIs\n(JPL Horizons, CAD, Fireball, EONET,\nNASA Images, SIMBAD, MAST)"]
    end

    subgraph ETL["Modular ETL Pipeline (pipelines/)"]
        EX["SafeExtractor\n(HTTPS, allowlist, retries, ETag, SHA-256)"]
        CL["Cleaning & Unit Norm.\n(no 0-fill, % vs ppm, BKJD/BJD, Msini)"]
        VAL["Scientific Validator\n(context-aware checks + quarantine)"]
        ER["Entity Resolution\n(42,541 cross-catalog aliases)"]
        FE["Physics Feature Eng.\n(density, g, v_esc, L, S, T_eq, Kopparapu HZ)"]
        LD["Transactional DB Loader\n(idempotent upserts + run logs)"]
    end

    subgraph Storage["Storage Layer"]
        DB[("SQLite / PostgreSQL\nplanets, stars, tess_candidates,\nobject_aliases, atmospheric_spectra,\nmolecular_evidence, solar_system_bodies,\nimage_assets, data_sources,\ningestion_runs, data_quality_results")]
        PROC["Processed CSVs\n(data/processed/ — 20.67 MB)"]
        MLDS["Versioned ML Splits\n(data/training/ — 1.81 MB)"]
        MOD["Model Registry & Artifacts\n(models/ — 15.12 MB)"]
    end

    subgraph Serving["API & Frontend"]
        BE["FastAPI\n(/api/*, /api/archive/*,\n/api/space/*, /api/v1/*)"]
        FEUI["React + TypeScript + TanStack Query\n(frontend/)"]
    end

    L --> CL
    TAP --> EX --> CL
    CL --> VAL --> ER --> FE --> LD
    LD --> DB
    FE --> PROC --> MLDS --> MOD
    API --> BE
    DB --> BE
    MOD --> BE
    BE --> FEUI
```

## ETL Stage Flow

```mermaid
flowchart LR
    A["Source Discovery"] --> B["Dataset Inventory"]
    B --> C["Schema Validation"]
    C --> D["Scientific Cleaning"]
    D --> E["Unit Normalization"]
    E --> F["Entity Resolution"]
    F --> G["Feature Engineering"]
    G --> H["Quality Check & Quarantine"]
    H --> I["Idempotent DB Load"]
    I --> J["EDA & ML Splits"]
    J --> K["API Serving & Monitoring"]
```

## Storage Strategy by Data Category

| Category | Strategy | Location |
|---|---|---|
| Confirmed exoplanets (`PSCompPars`) | Normalized DB + processed CSV | `planets` (6,488 rows) |
| Host stars (`STELLARHOSTS`) | Deduplicated DB (best solution per host) | `stars` (5,350 rows) |
| Entity resolution aliases | Indexed DB table | `object_aliases` (42,541 rows) |
| TESS TOI candidates | Normalized DB + processed CSV | `tess_candidates` (8,183 rows) |
| Kepler KOI | Versioned local ML dataset (group-split) | `data/training/kepler_koi_v1/` |
| PHL Habitable Worlds Catalog | Versioned local reference + ML proxy splits | `data/training/habitability_proxy_v1/` |
| Atmospheric spectra metadata | Normalized DB (`table.csv` snapshot) | `atmospheric_spectra` (1,495 rows) |
| Molecular evidence | DOI-cited DB with abiotic alternatives | `molecular_evidence` (6 rows) |
| Solar System bodies & moons | Reference JSON + DB | `solar_system_bodies` (25 bodies) |
| Image asset metadata | Metadata JSON + DB | `image_assets` (3 records) |
| Kepler/TESS FITS light curves | On-demand via MAST (not bulk-downloaded) | Bounded API / future cache |
| ESA Gaia DR3 | Targeted ADQL on-demand (disabled for bulk) | N/A |
| Full HITRAN / ExoMol line lists | Intentionally not bulk-downloaded | Targeted future subset |
| Live Solar System positions | JPL Horizons API + DB cache | `external_cache` |
