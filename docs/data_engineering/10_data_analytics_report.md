# 10 — Data Analytics Report (EDA)

Generated reproducibly from `python scripts/generate_eda.py`. Machine-readable source: `reports/eda/eda_summary.json`.

## Summary Across Scientific Modules

| Module | Dataset | Records | Key Notes |
|---|---|---:|---|
| Exoplanets | `PSCompPars` (clean) | 6,488 unique planets | 4,803 Transit, 1,207 RV, 296 Microlensing, 99 Imaging, 29 TTV, 17 ETV, 17 Astrometry |
| Stellar Hosts | `STELLARHOSTS` (clean) | 5,350 unique stars | Deduplicated from 48,196 rows (6,730 exact dupes removed) |
| TESS Detection | `TOI` (clean) | 8,183 TOIs | Transit depth normalized ppm → fraction; time system `BJD` |
| Kepler Detection | `cumulative` KOI | 9,564 KOIs / 8,214 `kepid` | Transit depth normalized ppm → fraction; time system `BKJD` |
| Habitability | PHL `hwc.csv` | 5,599 planets | Proxy labels: `0` = 5,529, `1` = 29 (conservative), `2` = 41 (optimistic) |
| Biosignatures | NASA Atmospheric Spectroscopy | 1,495 unique spectra | From 1,898 raw rows (9 exact dupes + 394 collapsed key matches) |
| JWST Summary | `table_observations_summary.csv` | 744 unique obs | From 764 raw rows (20 exact dupes removed) |
| Solar System | JPL / NSSDC reference | 25 bodies | 1 star, 8 planets, 3 dwarf planets, 13 major moons |

## Generated Visualizations

- `reports/eda/figures/discovery_trends.png` — Confirmed exoplanet discoveries by year & discovery method
- `reports/eda/figures/radius_period_distribution.png` — Log-log radius vs. orbital period colored by Kopparapu HZ class
- `reports/eda/figures/atmospheric_spectra_coverage.png` — Transmission vs. Eclipse vs. Direct Imaging spectra coverage

## Scientific Caveats

1. **Observational Selection Bias**: Transit surveys strongly favor close-in, larger planets; RV favors massive close-in planets. Raw counts do NOT reflect true galactic planet occurrence rates.
2. **Correlation ≠ Causation**: Observed relationships between stellar metallicity, orbital period, and planet radius reflect both astrophysical formation and survey sensitivity.
3. **Habitability Proxy Disclaimer**: Kopparapu HZ classes and PHL `P_HABITABLE` describe physical suitability under stated modeling assumptions, **never** the probability of extraterrestrial life.
