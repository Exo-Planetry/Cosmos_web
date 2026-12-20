# 02 — Existing Dataset Inventory

Generated: `2026-12-20T08:40:56.770653+00:00`  
Total files scanned: **25**  
Total footprint: **107.67 MB** (112,904,620 bytes)  
Total rows across CSVs: **281,626**  
Byte-identical duplicate files detected: **0**

## File Inventory

| File Path | Type | Size | Rows | Cols | Missing % | Exact Dupes | Domain | Quality | Recommended Action |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| `data/Habitable/hwc.csv` | CSV | 6.39 MB | 5599 | 118 | 12.71 | 0 | habitability | good | keep & version as habitability proxy reference |
| `data/Habitable/hwc.sav` | SAV | 5.49 MB | N/A | N/A | N/A | N/A | habitability | binary_not_parsed_safely | archive/keep (binary IDL/SPSS format; use sibling CSV hwc.csv for ETL) |
| `data/Kepler/cumulative_2026.12.19_23.37.35.csv` | CSV | 3.49 MB | 9564 | 49 | 8.56 | 0 | detection_transit_ml | good | keep & version for ML (Kepler KOI classification dataset) |
| `data/Kepler/fpwg_2026.12.20_00.17.16.csv` | CSV | 417.14 KB | 9564 | 9 | 28.37 | 0 | detection_transit_ml | good | keep (supplementary Kepler vetting/TCE/name cross-reference) |
| `data/Kepler/kep_conf_names_2026.12.20_00.17.44.csv` | CSV | 123.02 KB | 2817 | 4 | 0.64 | 0 | detection_transit_ml | good | keep (supplementary Kepler vetting/TCE/name cross-reference) |
| `data/Kepler/koiapp_2026.12.20_00.16.55.csv` | CSV | 779.30 KB | 9564 | 9 | 17.64 | 0 | detection_transit_ml | good | keep (supplementary Kepler vetting/TCE/name cross-reference) |
| `data/Kepler/q1_q17_dr25_tce_2026.12.20_00.17.29.csv` | CSV | 8.14 MB | 34032 | 26 | 0.0 | 0 | detection_transit_ml | good | keep (supplementary Kepler vetting/TCE/name cross-reference) |
| `data/Planetary Systems/directimaging_2026.12.19_23.33.48.csv` | CSV | 39.56 KB | 49 | 101 | 35.85 | 0 | detection_direct_imaging | needs_cleaning | keep & clean (direct imaging catalog) |
| `data/Planetary Systems/ML_2026.12.19_23.33.25.csv` | CSV | 631.18 KB | 927 | 75 | 22.77 | 0 | detection_microlensing | good | keep & clean (microlensing catalog) |
| `data/Planetary Systems/PS_2026.12.19_23.34.41.csv` | CSV | 29.75 KB | 26 | 92 | 38.55 | 0 | catalog_planetary_systems | needs_cleaning | keep & review |
| `data/Planetary Systems/PS_2026.12.19_23.35.29.csv` | CSV | 29.75 KB | 26 | 92 | 38.55 | 0 | catalog_planetary_systems | needs_cleaning | keep & review |
| `data/Planetary Systems/PSCompPars_2026.12.19_23.36.22.csv` | CSV | 3.88 MB | 6488 | 84 | 13.24 | 0 | catalog_exoplanets_composite | good | keep & ingest (primary canonical confirmed exoplanets catalog) |
| `data/Planetary Systems/STELLARHOSTS_2026.12.19_23.35.51.csv` | CSV | 25.41 MB | 48196 | 44 | 20.39 | 6730 | catalog_stellar_hosts | good | keep & ingest (primary stellar hosts catalog) |
| `data/Planetary Systems/table.csv` | CSV | 302.72 KB | 1898 | 11 | 11.06 | 9 | biosignatures_spectroscopy | good | keep & inspect (atmospheric spectroscopy summary) |
| `data/Planetary Systems/table_observations_summary.csv` | CSV | 243.61 KB | 764 | 37 | 2.89 | 20 | biosignatures_spectroscopy_summary | good | keep & inspect (atmospheric spectroscopy summary) |
| `data/Planetary Systems/transit.csv` | CSV | 29.14 MB | 36536 | 71 | 26.52 | 41 | detection_transit | good | keep & inspect (high-volume multi-solution transit catalog; prefer filtered DB view over duplicating CSVs) |
| `data/reference/direct_imaging_catalog.csv` | CSV | 42.85 KB | 323 | 25 | 40.25 | 63 | detection_direct_imaging | needs_cleaning | keep (legacy runtime snapshot) — migrate consumers to normalized DB seeded from PSCompPars |
| `data/reference/microlensing_catalog.csv` | CSV | 145.08 KB | 671 | 55 | 56.34 | 0 | detection_microlensing | needs_cleaning | keep (legacy runtime snapshot) — migrate consumers to normalized DB seeded from PSCompPars |
| `data/reference/transit_catalog.csv` | CSV | 8.08 MB | 32014 | 48 | 34.2 | 5384 | detection_transit | needs_cleaning | keep (legacy runtime snapshot) — migrate consumers to normalized DB seeded from PSCompPars |
| `data/Transit Surveys/k2_conf_names_2026.12.20_00.18.55.csv` | CSV | 19.27 KB | 584 | 3 | 0.06 | 0 | detection_transit | good | keep (supplementary transit survey catalog for entity resolution/cross-survey analysis) |
| `data/Transit Surveys/k2pandc_2026.12.20_00.18.45.csv` | CSV | 3.63 MB | 4086 | 94 | 35.67 | 13 | detection_transit | needs_cleaning | keep (supplementary transit survey catalog for entity resolution/cross-survey analysis) |
| `data/Transit Surveys/KELTP_2026.12.20_00.19.03.csv` | CSV | 5.97 MB | 66637 | 10 | 0.0 | 0 | detection_transit | good | keep (supplementary transit survey catalog for entity resolution/cross-survey analysis) |
| `data/Transit Surveys/PS_2026.12.20_00.18.17.csv` | CSV | 1.06 MB | 1031 | 92 | 15.39 | 0 | detection_transit | good | keep & review |
| `data/Transit Surveys/TOI_2026.12.20_00.18.35.csv` | CSV | 4.02 MB | 8183 | 65 | 12.88 | 0 | detection_transit | good | keep & ingest (TESS Objects of Interest snapshot) |
| `data/Transit Surveys/XO_2026.12.20_00.19.13.csv` | CSV | 248.00 KB | 2047 | 13 | 1.67 | 0 | detection_transit | good | keep (supplementary transit survey catalog for entity resolution/cross-survey analysis) |

## Byte-Identical Duplicates

- None detected.

## Existing Application Consumers vs. Unused Datasets

### Actively Consumed Prior to ETL
- `data/reference/direct_imaging_catalog.csv`: app/services/exoplanet_archive.py:load_local_reference_method('direct_imaging')
- `data/reference/microlensing_catalog.csv`: app/services/exoplanet_archive.py:load_local_reference_method('microlensing')
- `data/reference/transit_catalog.csv`: app/db/seed.py:seed_reference(), app/services/exoplanet_archive.py:predict_transit_ephemeris()

### Newly Added / Unused Prior to ETL
- `data/Habitable/hwc.csv`
- `data/Habitable/hwc.sav`
- `data/Kepler/cumulative_2026.12.19_23.37.35.csv`
- `data/Kepler/fpwg_2026.12.20_00.17.16.csv`
- `data/Kepler/kep_conf_names_2026.12.20_00.17.44.csv`
- `data/Kepler/koiapp_2026.12.20_00.16.55.csv`
- `data/Kepler/q1_q17_dr25_tce_2026.12.20_00.17.29.csv`
- `data/Planetary Systems/directimaging_2026.12.19_23.33.48.csv`
- `data/Planetary Systems/ML_2026.12.19_23.33.25.csv`
- `data/Planetary Systems/PS_2026.12.19_23.34.41.csv`
- `data/Planetary Systems/PS_2026.12.19_23.35.29.csv`
- `data/Planetary Systems/PSCompPars_2026.12.19_23.36.22.csv`
- `data/Planetary Systems/STELLARHOSTS_2026.12.19_23.35.51.csv`
- `data/Planetary Systems/table.csv`
- `data/Planetary Systems/table_observations_summary.csv`
- `data/Planetary Systems/transit.csv`
- `data/Transit Surveys/k2_conf_names_2026.12.20_00.18.55.csv`
- `data/Transit Surveys/k2pandc_2026.12.20_00.18.45.csv`
- `data/Transit Surveys/KELTP_2026.12.20_00.19.03.csv`
- `data/Transit Surveys/PS_2026.12.20_00.18.17.csv`
- `data/Transit Surveys/TOI_2026.12.20_00.18.35.csv`
- `data/Transit Surveys/XO_2026.12.20_00.19.13.csv`

## Key Findings: Available vs. Missing vs. On-Demand

- **Available Locally**: `PSCompPars` (composite exoplanets), `STELLARHOSTS` (host stars), Kepler `cumulative` KOI, `fpwg`, `koiapp`, `kep_conf_names`, `q1_q17_dr25_tce`, TESS `TOI`, `k2pandc`, `k2_conf_names`, `KELTP`, `XO`, `ML` (microlensing), `directimaging`, `table.csv` / `table_observations_summary.csv` (atmospheric spectroscopy), PHL `hwc.csv` (+ binary `hwc.sav`), and legacy `data/reference/*.csv`.
- **Missing Locally (Lightweight Reference — Added via ETL)**: Structured Solar System physical/orbital/atmosphere/composition/moon reference dataset (`data/raw/solar_system/`), molecular reference metadata table (without downloading entire HITRAN/ExoMol line lists), and canonical image asset metadata registry (`assets/metadata/`).
- **Intentionally Accessed On-Demand / API (NOT Bulk Downloaded)**: Kepler/TESS FITS light curves (MAST), full ESA Gaia DR3 catalog, full HITRAN/ExoMol line lists, raw direct-imaging FITS files, and time-dependent JPL Horizons ephemerides.
- **Security Note**: `data/Habitable/hwc.sav` is a binary SPSS/IDL file and was **not** deserialized. Use the plain-text sibling `data/Habitable/hwc.csv`.
